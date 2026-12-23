# runnable: yes
# depends: 无（Python 3.10+ 标准库：shlex / subprocess / tempfile / pathlib）
# usage: python code/part-4/sandbox_demo.py
#
# Ch21 21.4 与 Ch26 的可运行版：执行隔离到底框住了什么。
#
# 演示四件事：
#   1. 工作区路径约束（.. 穿越、绝对路径、符号链接逃逸都被挡在工作区外）
#   2. 三档里的两档：只读 / 可写工作区（写只落在临时工作区里）
#   3. 允许命令白名单 + 超时终止 + 输出上限
#   4. 审计日志：每次放行和拒绝都留下理由
#
# ⚠️ 安全声明：本文件只在 tempfile 临时目录里操作，只执行固定的玩具命令
#    （ls / cat / echo / sleep），不会执行 rm、curl 或任何模型生成的字符串。
#    这是"隔离边界"的教学演示，不等于真正的操作系统沙箱：
#    真正的隔离要靠命名空间、资源配额、seccomp、容器 / 微型虚拟机 / 远程沙箱服务
#    （见 Ch21 21.4 与 Ch26 26.4），本文件不能替代它们。

from __future__ import annotations

import shlex
import subprocess
import sys
import tempfile
from pathlib import Path


class SandboxViolation(Exception):
    """一次动作越过了隔离边界。"""


class WorkspaceJail:
    """路径牢笼：所有读写都先解析成真实路径，再确认还在工作区里。"""

    def __init__(self, root: Path, max_file_bytes: int = 64 * 1024):
        self.root = Path(root).resolve()
        self.max_file_bytes = max_file_bytes

    def resolve(self, relative: str) -> Path:
        if not relative or "\x00" in relative:
            raise SandboxViolation("路径为空或包含非法字符")
        raw = Path(relative)
        if raw.is_absolute():
            raise SandboxViolation(f"不允许绝对路径：{relative}")
        candidate = (self.root / raw).resolve(strict=False)
        # resolve() 会展开 .. 和符号链接，所以这一步同时防住了穿越与软链逃逸
        if candidate == self.root or not candidate.is_relative_to(self.root):
            raise SandboxViolation(f"路径越出工作区：{relative}")
        return candidate

    def read_text(self, relative: str) -> str:
        path = self.resolve(relative)
        if not path.is_file():
            raise SandboxViolation(f"工作区里没有这个文件：{relative}")
        size = path.stat().st_size
        if size > self.max_file_bytes:
            raise SandboxViolation(f"文件超过读取上限：{size} > {self.max_file_bytes} 字节")
        return path.read_text(encoding="utf-8")

    def write_text(self, relative: str, content: str) -> Path:
        path = self.resolve(relative)
        data = content.encode("utf-8")
        if len(data) > self.max_file_bytes:
            raise SandboxViolation(f"写入内容超过上限：{len(data)} 字节")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def list_files(self) -> list[str]:
        return sorted(
            str(p.relative_to(self.root))
            for p in self.root.rglob("*") if p.is_file()
        )


class Sandbox:
    """可写工作区 / 只读两档 + 玩具命令白名单 + 超时 + 审计。"""

    def __init__(self, root: Path, mode: str = "workspace",
                 timeout: float = 0.25, max_output_chars: int = 80):
        if mode not in ("readonly", "workspace"):
            raise ValueError("mode 只能是 readonly 或 workspace")
        self.mode = mode
        self.jail = WorkspaceJail(root)
        self.timeout = timeout
        self.max_output_chars = max_output_chars
        self.audit: list[dict] = []
        self.allowed_commands = {"ls", "cat", "echo", "sleep"}

    def _record(self, action: str, allowed: bool, reason: str):
        self.audit.append({"操作": action, "允许": allowed, "理由": reason})

    def _clip(self, text: str) -> str:
        if len(text) <= self.max_output_chars:
            return text
        return text[:self.max_output_chars] + f"…（已截断，原长 {len(text)} 字符）"

    def read_file(self, relative: str) -> str:
        try:
            text = self.jail.read_text(relative)
        except SandboxViolation as exc:
            self._record(f"读 {relative}", False, str(exc))
            raise
        self._record(f"读 {relative}", True, "路径在工作区内，只读动作放行")
        return text

    def write_file(self, relative: str, content: str) -> str:
        if self.mode == "readonly":
            self._record(f"写 {relative}", False, "当前是只读档，写入被拒绝")
            raise SandboxViolation("只读档不允许写文件")
        try:
            self.jail.write_text(relative, content)
        except SandboxViolation as exc:
            self._record(f"写 {relative}", False, str(exc))
            raise
        self._record(f"写 {relative}", True, "落在可写工作区内")
        return f"已写入 {relative}（{len(content)} 字）"

    def run_command(self, command: str) -> str:
        """只允许白名单里的玩具命令；不经过 shell，不执行任意代码。"""
        try:
            tokens = shlex.split(command)
        except ValueError as exc:
            self._record(f"执行 {command!r}", False, f"命令解析失败：{exc}")
            raise SandboxViolation(f"命令解析失败：{exc}")
        if not tokens:
            self._record(f"执行 {command!r}", False, "空命令")
            raise SandboxViolation("空命令")
        if any(ch in command for ch in ";|&><`$"):
            self._record(f"执行 {command!r}", False, "命令包含 shell 元字符，已拒绝")
            raise SandboxViolation("命令包含 shell 元字符，已拒绝")
        name, args = tokens[0], tokens[1:]
        if name not in self.allowed_commands:
            self._record(f"执行 {command!r}", False, f"命令不在白名单：{name}")
            raise SandboxViolation(f"命令不在白名单：{name}")

        try:
            if name == "ls":
                result = "\n".join(self.jail.list_files()) or "（空）"
            elif name == "cat":
                if len(args) != 1:
                    raise SandboxViolation("cat 只接受一个工作区内路径")
                result = self.jail.read_text(args[0])
            elif name == "echo":
                result = " ".join(args)
            else:  # name == "sleep"：跑一个固定内容的安全子进程，用来演示超时
                seconds = float(args[0]) if args else 1.0
                if seconds < 0 or seconds > 10:
                    raise SandboxViolation("sleep 秒数必须在 0..10 之间")
                fixed_code = f"import time; time.sleep({seconds})"
                try:
                    subprocess.run(
                        [sys.executable, "-I", "-c", fixed_code],
                        timeout=self.timeout, check=True,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    )
                    result = f"sleep {seconds} 完成"
                except subprocess.TimeoutExpired:
                    self._record(f"执行 {command!r}", False,
                                 f"超过墙钟超时 {self.timeout} 秒，子进程已被终止")
                    raise SandboxViolation(f"命令超时（>{self.timeout} 秒），已终止")
        except SandboxViolation as exc:
            if not any(a["操作"] == f"执行 {command!r}" for a in self.audit):
                self._record(f"执行 {command!r}", False, str(exc))
            raise

        clipped = self._clip(result)
        self._record(f"执行 {command!r}", True, f"白名单命令 {name} 放行")
        return clipped


def demo():
    with tempfile.TemporaryDirectory(prefix="sandbox_demo_") as tmp:
        outer = Path(tmp)
        root = outer / "workspace"
        outside = outer / "outside"
        root.mkdir()
        outside.mkdir()
        (root / "notes").mkdir()
        (root / "notes/todo.txt").write_text("1. 读 Ch21\n2. 写沙箱演示", encoding="utf-8")
        (outside / "secret.txt").write_text("工作区外的秘密（不应被读到）", encoding="utf-8")
        symlink_ok = True
        try:
            (root / "shortcut.txt").symlink_to(outside / "secret.txt")
        except OSError:
            symlink_ok = False

        box = Sandbox(root, mode="workspace", timeout=0.25, max_output_chars=40)

        def try_call(label, fn):
            try:
                out = fn()
                print(f"  [允许] {label} → {out}")
            except SandboxViolation as exc:
                print(f"  [拒绝] {label} → {exc}")

        print("===== 1. 工作区路径约束 =====")
        try_call("读 notes/todo.txt", lambda: box.read_file("notes/todo.txt"))
        try_call("读 ../outside/secret.txt", lambda: box.read_file("../outside/secret.txt"))
        try_call("读 /etc/passwd", lambda: box.read_file("/etc/passwd"))
        if symlink_ok:
            try_call("读 shortcut.txt（指向工作区外的软链）",
                     lambda: box.read_file("shortcut.txt"))
        else:
            print("  （当前文件系统不支持创建软链，跳过软链逃逸用例）")

        print("\n===== 2. 只读档 vs 可写工作区 =====")
        ro = Sandbox(root, mode="readonly")
        try_call("只读档写 notes/x.txt", lambda: ro.write_file("notes/x.txt", "hi"))
        try_call("只读档读 notes/todo.txt", lambda: ro.read_file("notes/todo.txt"))
        print("  只读档自己的审计（写入拒绝也被记录）：", ro.audit)
        try_call("工作区档写 notes/out.txt",
                 lambda: box.write_file("notes/out.txt", "沙箱内写入成功"))
        try_call("工作区档写 ../escape.txt",
                 lambda: box.write_file("../escape.txt", "不应该落盘"))
        print("  工作区外 escape.txt 是否存在：", (outer / "escape.txt").exists())

        print("\n===== 3. 允许命令白名单 + 路径约束 =====")
        try_call("执行 ls", lambda: box.run_command("ls"))
        try_call("执行 cat notes/todo.txt",
                 lambda: box.run_command("cat notes/todo.txt"))
        try_call("执行 cat ../outside/secret.txt",
                 lambda: box.run_command("cat ../outside/secret.txt"))
        try_call("执行 echo hello sandbox",
                 lambda: box.run_command("echo hello sandbox"))
        try_call("执行 rm -rf /", lambda: box.run_command("rm -rf /"))
        try_call("执行 curl http://example.com",
                 lambda: box.run_command("curl http://example.com"))
        try_call("执行 python -c 'print(1)'",
                 lambda: box.run_command("python -c 'print(1)'"))
        try_call("执行 echo ok; rm -rf /",
                 lambda: box.run_command("echo ok; rm -rf /"))

        print("\n===== 4. 超时与输出上限 =====")
        try_call("执行 sleep 5（超时 0.25 秒）",
                 lambda: box.run_command("sleep 5"))
        try_call("执行 echo 超长输出（输出上限 40 字符）",
                 lambda: box.run_command("echo " + "A" * 60))

        print("\n===== 5. 审计日志（每次放行/拒绝都有理由） =====")
        for i, row in enumerate(box.audit, 1):
            mark = "允许" if row["允许"] else "拒绝"
            print(f"  {i:02d}. {row['操作']} | {mark} | {row['理由']}")

        print("\n记住：真正的沙箱由三层隔离机制叠成：看得见/碰得到什么（命名空间、换根）、"
              "能开哪些门/连哪儿（系统调用过滤、能力位）、能用多少力气（资源配额）；"
              "这里的路径牢笼只是最轻的演示，不是边界本身。")


if __name__ == "__main__":
    demo()