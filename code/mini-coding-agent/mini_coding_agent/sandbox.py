# runnable: yes
# depends: 无（Python 3.10+ 标准库：dataclasses / pathlib / shlex / subprocess）
# usage: 由工具层、主循环和测试导入使用
"""工作区沙箱：把文件与命令都关在指定目录里。

这不是生产级安全沙箱！它只做三件教学上最重要的事：
1. 文件路径不能逃出工作区（绝对路径、``..``、符号链接逃逸都拒绝）；
2. 只允许白名单里的少量命令，并且不经过 shell；
3. 命令有超时和输出上限，不会无限挂起或打印海量内容。

真正的隔离需要操作系统级手段（容器、命名空间、权限位、远程沙箱等）。
"""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


class SandboxError(Exception):
    """沙箱相关错误的基类。"""


class SandboxViolation(SandboxError):
    """一次操作越过了沙箱边界，或者违反了命令白名单。"""


# 默认只放行教学和测试需要的小命令。``python3`` / ``python`` 会映射到当前解释器。
DEFAULT_ALLOWED_COMMANDS = ("python3", "python", "pytest", "ls", "cat", "echo", "pwd")

# 遍历目录时跳过的目录：版本库内部、缓存和虚拟环境通常又大又敏感。
SKIP_DIR_NAMES = frozenset({".git", "__pycache__", ".pytest_cache", ".venv", "venv"})

# 一层命令字符串里不希望出现的 shell 元字符。我们本来就不经过 shell，
# 提前拒绝是为了避免误以为 ``a; b`` 会执行两条命令。
_SHELL_META_CHARS = set(";|&><`$\n\r")

# 允许作为 ``python -m`` 模块运行的少量测试模块。
_ALLOWED_PYTHON_MODULES = frozenset({"unittest", "pytest", "py_compile"})

# 环境变量里含这些词的，不传给子进程，避免把密钥顺手泄漏给测试命令。
_SECRET_ENV_HINTS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL")


@dataclass
class CommandResult:
    """一次受限命令执行的结果，字段都是普通 JSON 可序列化的值。"""

    command: str
    argv: list[str]
    returncode: int | None
    stdout: str
    stderr: str
    timed_out: bool
    duration_ms: float
    truncated: bool = False

    @property
    def ok(self) -> bool:
        """退出码为 0 且没有超时，才算成功。"""
        return self.returncode == 0 and not self.timed_out

    def to_dict(self) -> dict:
        return {
            "command": self.command,
            "returncode": self.returncode,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "timed_out": self.timed_out,
            "duration_ms": round(self.duration_ms, 2),
            "truncated": self.truncated,
            "ok": self.ok,
        }


def _clip_text(text: str, limit: int) -> tuple[str, bool]:
    """把过长输出截断，返回 (截断后的文本, 是否发生过截断)。"""
    if limit <= 0:
        return "", bool(text)
    if len(text) <= limit:
        return text, False
    marker = f"\n…（输出过长，已截断；原长度 {len(text)} 字符）"
    keep = max(0, limit - len(marker))
    return text[:keep] + marker, True


def _safe_env() -> dict[str, str]:
    """给子进程准备一份去掉敏感变量的环境。"""
    env: dict[str, str] = {}
    for key, value in os.environ.items():
        upper = key.upper()
        if upper.startswith("MINI_AGENT_"):
            continue
        if any(hint in upper for hint in _SECRET_ENV_HINTS):
            continue
        env[key] = value
    # 不往工作区里写 .pyc，保证演示和测试不留下额外文件。
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


class Sandbox:
    """受控工作区。所有路径都先解析成真实路径，再检查是否仍在根目录下。"""

    def __init__(
        self,
        root: str | Path,
        *,
        mode: str = "workspace",
        allowed_commands: Iterable[str] | None = None,
        timeout: float = 10.0,
        max_timeout: float = 60.0,
        max_file_bytes: int = 1_000_000,
        max_output_chars: int = 20_000,
    ) -> None:
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise FileNotFoundError(f"工作区不存在或不是目录：{root}")
        if mode not in ("workspace", "readonly"):
            raise ValueError("mode 只能是 'workspace' 或 'readonly'")
        if timeout <= 0 or max_timeout <= 0:
            raise ValueError("超时时间必须大于 0")
        self.mode = mode
        self.allowed_commands = frozenset(allowed_commands or DEFAULT_ALLOWED_COMMANDS)
        self.timeout = float(timeout)
        self.max_timeout = float(max_timeout)
        self.max_file_bytes = int(max_file_bytes)
        self.max_output_chars = int(max_output_chars)
        # 审计流水：每次命令放行/拒绝都记下来，方便教学时回看。
        self.audit: list[dict] = []

    # ---- 路径安全 -----------------------------------------------------

    def resolve(self, relative: str | Path) -> Path:
        """把工作区内的相对路径解析成绝对路径；越界就抛 SandboxViolation。

        规则：
        - 不允许空路径、NUL 字符；
        - 不允许绝对路径（统一使用相对工作区的路径，避免机器差异）；
        - 显式拒绝任何 ``..`` 分量（不做“夹回工作区”的模糊处理）；
        - 用 ``resolve()`` 展开符号链接后再次确认仍在工作区内。
        """
        raw = str(relative) if relative is not None else ""
        if not raw or "\x00" in raw:
            raise SandboxViolation("路径为空或包含非法字符")
        path_obj = Path(raw)
        if path_obj.is_absolute():
            raise SandboxViolation(f"不允许绝对路径，请使用工作区内的相对路径：{raw}")
        if any(part == ".." for part in path_obj.parts):
            raise SandboxViolation(f"路径包含 '..'，试图越出工作区：{raw}")

        candidate = (self.root / path_obj).resolve(strict=False)
        if candidate != self.root and not candidate.is_relative_to(self.root):
            raise SandboxViolation(f"路径解析后越出工作区：{raw}")
        return candidate

    def relative(self, path: Path) -> str:
        """把工作区内的绝对路径转成统一的 POSIX 风格相对路径。"""
        resolved = path.resolve(strict=False)
        if not resolved.is_relative_to(self.root):
            raise SandboxViolation(f"路径越出工作区：{path}")
        rel = resolved.relative_to(self.root).as_posix()
        return rel or "."

    # ---- 文件读写 -----------------------------------------------------

    def read_text(self, relative: str | Path) -> str:
        """读取工作区内的 UTF-8 文本文件，超过大小上限会拒绝。"""
        path = self.resolve(relative)
        if not path.exists():
            raise SandboxViolation(f"文件不存在：{relative}")
        if not path.is_file():
            raise SandboxViolation(f"不是普通文件：{relative}")
        size = path.stat().st_size
        if size > self.max_file_bytes:
            raise SandboxViolation(
                f"文件过大：{size} 字节（上限 {self.max_file_bytes} 字节）"
            )
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise SandboxViolation(f"文件不是 UTF-8 文本：{relative}") from exc

    def write_text(self, relative: str | Path, content: str) -> Path:
        """写入工作区内的文本文件，必要时创建父目录。"""
        if self.mode == "readonly":
            raise SandboxViolation("当前工作区是只读模式，禁止写文件")
        if not isinstance(content, str):
            raise SandboxViolation("写入内容必须是字符串")
        path = self.resolve(relative)
        if path == self.root:
            raise SandboxViolation("不能把工作区根目录当作文件写入")
        data = content.encode("utf-8")
        if len(data) > self.max_file_bytes:
            raise SandboxViolation(
                f"写入内容过大：{len(data)} 字节（上限 {self.max_file_bytes} 字节）"
            )
        if path.exists() and not path.is_file():
            raise SandboxViolation(f"目标是目录，不能写入：{relative}")
        path.parent.mkdir(parents=True, exist_ok=True)
        # 创建父目录后再检查一遍，防止中间某段是刚被替换的符号链接。
        resolved = path.resolve(strict=False)
        if not resolved.is_relative_to(self.root):
            raise SandboxViolation(f"路径解析后越出工作区：{relative}")
        path.write_text(content, encoding="utf-8")
        return path

    def iter_files(self, base: str | Path = ".") -> list[str]:
        """列出工作区（或其中某个子目录）里的文件，返回排序后的相对路径。"""
        base_path = self.resolve(base)
        if not base_path.exists():
            raise SandboxViolation(f"目录或文件不存在：{base}")
        if base_path.is_file():
            return [self.relative(base_path)]
        if not base_path.is_dir():
            raise SandboxViolation(f"不是普通目录：{base}")

        found: list[str] = []
        for dirpath, dirnames, filenames in os.walk(base_path, followlinks=False):
            current = Path(dirpath)
            # 原地过滤，os.walk 就不会进入这些目录；同时剔除指向外部的符号链接目录。
            kept_dirs: list[str] = []
            for name in sorted(dirnames):
                candidate_dir = current / name
                if name in SKIP_DIR_NAMES:
                    continue
                if candidate_dir.is_symlink():
                    try:
                        target = candidate_dir.resolve(strict=True)
                    except OSError:
                        continue
                    if not target.is_relative_to(self.root):
                        continue
                kept_dirs.append(name)
            dirnames[:] = kept_dirs

            for name in sorted(filenames):
                full = current / name
                try:
                    resolved = full.resolve(strict=True)
                except OSError:
                    continue
                if not resolved.is_relative_to(self.root):
                    # 指向工作区外的文件符号链接：不暴露给 grep / find。
                    continue
                if not resolved.is_file():
                    continue
                found.append(self.relative(full))
        return sorted(set(found))

    # ---- 受限命令 -----------------------------------------------------

    def _resolve_command_args(self, tokens: list[str], *, allow_flags: bool = True) -> None:
        """检查普通命令参数里不能夹带绝对路径或 ``..``。"""
        for token in tokens:
            if not token:
                continue
            if token.startswith("-") and allow_flags:
                # 支持 ``--path=../x`` 这种写法：等号后面的值也要检查。
                if "=" in token:
                    value = token.split("=", 1)[1]
                    if value.startswith("/") or value.startswith("\\"):
                        raise SandboxViolation(f"命令参数不能包含绝对路径：{token}")
                    if any(part == ".." for part in Path(value).parts):
                        raise SandboxViolation(f"命令参数不能包含 '..'：{token}")
                continue
            if token.startswith("/") or token.startswith("\\"):
                raise SandboxViolation(f"命令参数不能包含绝对路径：{token}")
            if any(part == ".." for part in Path(token).parts):
                raise SandboxViolation(f"命令参数不能包含 '..'：{token}")

    def _build_argv(self, tokens: list[str]) -> list[str]:
        """验证白名单命令并构造真正交给 subprocess 的参数列表。"""
        name = tokens[0]
        if "/" in name or "\\" in name:
            raise SandboxViolation(f"命令名不能带路径：{name}")
        if name not in self.allowed_commands:
            raise SandboxViolation(
                f"命令不在白名单：{name}；允许的命令：{', '.join(sorted(self.allowed_commands))}"
            )

        args = tokens[1:]
        if name in ("python", "python3"):
            if not args:
                raise SandboxViolation("python 命令需要指定脚本或 '-m unittest'")
            if args[0] == "-m":
                if len(args) < 2 or args[1] not in _ALLOWED_PYTHON_MODULES:
                    raise SandboxViolation(
                        "python -m 只允许 unittest、pytest、py_compile 这几个教学/测试模块"
                    )
                module_args = args[2:]
                self._resolve_command_args(module_args)
                # 也检查 -s / -p 等后面的非选项值（简单起见逐 token 已检查）。
                return [sys.executable, *args]
            if args[0].startswith("-"):
                raise SandboxViolation(
                    "为了减少误用，python 只允许运行工作区内脚本或 '-m unittest'，"
                    "不允许 -c / - 等直接执行代码的参数"
                )
            script = self.resolve(args[0])
            if not script.is_file():
                raise SandboxViolation(f"python 脚本不存在：{args[0]}")
            if script.suffix != ".py":
                raise SandboxViolation(f"python 只运行 .py 文件：{args[0]}")
            rest = args[1:]
            self._resolve_command_args(rest)
            return [sys.executable, str(script), *rest]

        if name == "pytest":
            self._resolve_command_args(args)
            return ["pytest", *args]

        if name == "ls":
            # 只支持无参数、-a，以及工作区内的路径参数。
            paths: list[str] = []
            for arg in args:
                if arg in ("-a", "--all"):
                    continue
                if arg.startswith("-"):
                    raise SandboxViolation(f"ls 不支持该参数：{arg}")
                resolved = self.resolve(arg)
                paths.append(str(resolved))
            return ["ls", *paths]

        if name == "cat":
            if not args:
                raise SandboxViolation("cat 需要至少一个工作区内文件")
            files: list[str] = []
            for arg in args:
                if arg.startswith("-"):
                    raise SandboxViolation(f"cat 不支持参数：{arg}")
                resolved = self.resolve(arg)
                if not resolved.is_file():
                    raise SandboxViolation(f"cat 目标不存在或不是文件：{arg}")
                files.append(str(resolved))
            return ["cat", *files]

        if name == "echo":
            # 不经过 shell，参数原样输出。
            return ["echo", *args]

        if name == "pwd":
            if args:
                raise SandboxViolation("pwd 不接受参数")
            return ["pwd"]

        raise SandboxViolation(f"暂不支持的命令：{name}")

    def run_command(
        self,
        command: str,
        *,
        cwd: str | Path = ".",
        timeout: float | None = None,
    ) -> CommandResult:
        """在工作区内执行一条白名单命令，返回结果而不是直接抛异常（超时也返回）。"""
        if not isinstance(command, str) or not command.strip():
            raise SandboxViolation("命令不能为空")
        if "\x00" in command:
            raise SandboxViolation("命令包含非法字符")
        if any(ch in _SHELL_META_CHARS for ch in command):
            raise SandboxViolation("命令包含 shell 元字符（; | & > < ` $ 等），已拒绝")
        try:
            tokens = shlex.split(command, posix=True)
        except ValueError as exc:
            raise SandboxViolation(f"命令解析失败：{exc}") from exc
        if not tokens:
            raise SandboxViolation("命令不能为空")

        cwd_path = self.resolve(cwd)
        if not cwd_path.is_dir():
            raise SandboxViolation(f"工作目录不存在或不是目录：{cwd}")

        argv = self._build_argv(tokens)

        if timeout is None:
            timeout_value = self.timeout
        else:
            try:
                timeout_value = float(timeout)
            except (TypeError, ValueError) as exc:
                raise SandboxViolation("timeout 必须是数字") from exc
            if timeout_value <= 0:
                raise SandboxViolation("timeout 必须大于 0")
            # 单次调用不能超过总上限，避免模型把超时调得离谱。
            timeout_value = min(timeout_value, self.max_timeout)

        started = time.perf_counter()
        timed_out = False
        returncode: int | None = None
        stdout = ""
        stderr = ""
        try:
            completed = subprocess.run(
                argv,
                cwd=str(cwd_path),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_value,
                shell=False,
                check=False,
                stdin=subprocess.DEVNULL,
                env=_safe_env(),
            )
            returncode = completed.returncode
            stdout = completed.stdout or ""
            stderr = completed.stderr or ""
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            stdout = _decode_partial(exc.stdout)
            stderr = _decode_partial(exc.stderr)
            if stderr:
                stderr += "\n"
            stderr += f"命令超时（>{timeout_value:g} 秒），子进程已被终止"
        except FileNotFoundError as exc:
            raise SandboxViolation(f"系统里找不到命令：{tokens[0]}") from exc

        duration_ms = (time.perf_counter() - started) * 1000.0
        stdout, cut_out = _clip_text(stdout, self.max_output_chars)
        stderr, cut_err = _clip_text(stderr, self.max_output_chars)
        result = CommandResult(
            command=command,
            argv=argv,
            returncode=returncode,
            stdout=stdout,
            stderr=stderr,
            timed_out=timed_out,
            duration_ms=duration_ms,
            truncated=cut_out or cut_err,
        )
        self.audit.append(
            {
                "kind": "command",
                "command": command,
                "allowed": True,
                "reason": f"白名单命令 {tokens[0]} 执行完成",
                "returncode": returncode,
                "timed_out": timed_out,
            }
        )
        return result


def _decode_partial(value: str | bytes | None) -> str:
    """超时异常里的 stdout/stderr 可能是 bytes，统一转成字符串。"""
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)
