# runnable: yes
# depends: 无（Python 3.10+ 标准库：json / pathlib）
# usage: 由 run_demo / CLI / 测试导入使用
"""简单验收：不看模型“说得多好”，只看工作区结果和 trace 是否达标。"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .sandbox import Sandbox, SandboxError
from .trace import TraceWriter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TASK_FILE = PROJECT_ROOT / "examples" / "task.json"
DEFAULT_REQUIRED_TRACE_EVENTS = ("run_start", "model_call", "tool_result", "run_end")


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str = ""


@dataclass
class EvalReport:
    task_id: str
    checks: list[CheckResult] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(check.passed for check in self.checks)

    @property
    def score(self) -> float:
        if not self.checks:
            return 0.0
        return sum(1 for check in self.checks if check.passed) / len(self.checks)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "passed": self.passed,
            "score": round(self.score, 3),
            "checks": [
                {"name": c.name, "passed": c.passed, "detail": c.detail}
                for c in self.checks
            ],
        }

    def lines(self) -> list[str]:
        total = len(self.checks)
        passed = sum(1 for check in self.checks if check.passed)
        lines = [f"验收 [{self.task_id}]：{passed}/{total} 项通过，总分 {self.score:.0%}"]
        for check in self.checks:
            mark = "通过" if check.passed else "失败"
            detail = f"：{check.detail}" if check.detail else ""
            lines.append(f"  [{mark}] {check.name}{detail}")
        return lines


def load_task_spec(path: str | Path | None = None) -> dict[str, Any]:
    """读取任务验收单 JSON；默认读取 examples/task.json。"""
    spec_path = Path(path) if path is not None else DEFAULT_TASK_FILE
    with spec_path.open(encoding="utf-8") as fh:
        spec = json.load(fh)
    if not isinstance(spec, dict):
        raise ValueError("任务验收单必须是 JSON 对象")
    if not isinstance(spec.get("expected"), dict):
        raise ValueError("任务验收单缺少 expected 对象")
    return spec


def check_file_contains(
    workspace: str | Path,
    rel_path: str,
    text: str,
    *,
    should_contain: bool = True,
) -> CheckResult:
    """检查工作区文件是否包含（或不包含）某段文本。"""
    try:
        content = Sandbox(workspace).read_text(rel_path)
    except (SandboxError, FileNotFoundError) as exc:
        return CheckResult(
            f"文件 {rel_path} 可读取",
            False,
            str(exc),
        )
    found = text in content
    ok = found if should_contain else not found
    if should_contain:
        name = f"{rel_path} 包含 {text!r}"
        detail = "" if ok else "没有找到期望的内容"
    else:
        name = f"{rel_path} 不再包含 {text!r}"
        detail = "" if ok else "旧的错误内容仍然存在"
    return CheckResult(name, ok, detail)


def check_test_command(
    workspace: str | Path,
    command: str,
    *,
    timeout: float = 10.0,
) -> CheckResult:
    """在沙箱里运行测试命令，只以退出码是否为 0 判通过。"""
    try:
        sandbox = Sandbox(workspace, timeout=timeout)
        result = sandbox.run_command(command)
    except (SandboxError, FileNotFoundError) as exc:
        return CheckResult(f"测试命令：{command}", False, str(exc))
    if result.ok:
        first_line = (result.stdout.strip().splitlines() or ["命令成功退出"])[0]
        return CheckResult(f"测试命令：{command}", True, first_line[:120])
    tail = (result.stderr.strip() or result.stdout.strip() or "无输出")
    tail_line = " | ".join(tail.splitlines()[-2:])[:200]
    return CheckResult(f"测试命令：{command}", False, tail_line)


def evaluate_workspace(
    workspace: str | Path,
    spec: dict[str, Any] | None = None,
) -> EvalReport:
    """按任务验收单检查文件内容与测试结果。"""
    task = load_task_spec() if spec is None else spec
    expected = task.get("expected", {})
    file_path = expected.get("file")
    checks: list[CheckResult] = []

    if file_path:
        for needle in expected.get("must_contain", []) or []:
            checks.append(check_file_contains(workspace, file_path, str(needle), should_contain=True))
        for needle in expected.get("must_not_contain", []) or []:
            checks.append(check_file_contains(workspace, file_path, str(needle), should_contain=False))

    test_command = expected.get("test_command")
    if test_command:
        timeout = float(expected.get("test_timeout", 10.0))
        checks.append(check_test_command(workspace, str(test_command), timeout=timeout))

    if not checks:
        checks.append(CheckResult("验收单至少有一项检查", False, "expected 里没有可执行检查"))
    return EvalReport(task_id=str(task.get("id", "unknown")), checks=checks)


def evaluate_trace(
    trace_path: str | Path,
    *,
    required_events: tuple[str, ...] | list[str] = DEFAULT_REQUIRED_TRACE_EVENTS,
    required_tools: tuple[str, ...] | list[str] = (),
) -> EvalReport:
    """检查 trace 里是否记录了完整闭环需要的事件和工具。"""
    checks: list[CheckResult] = []
    trace_file = Path(trace_path)
    if not trace_file.exists():
        return EvalReport(
            "trace", [CheckResult("读取 trace 文件", False, f"文件不存在：{trace_path}")]
        )
    try:
        records = TraceWriter.read(trace_file)
    except (OSError, ValueError) as exc:
        return EvalReport("trace", [CheckResult("读取 trace 文件", False, str(exc))])

    checks.append(CheckResult("trace 文件非空", bool(records), f"共 {len(records)} 条记录"))
    events = {record.get("event") for record in records}
    for event in required_events:
        checks.append(
            CheckResult(f"记录事件 {event}", event in events, "" if event in events else "未找到")
        )

    tool_names: set[str] = set()
    for record in records:
        if record.get("event") == "tool_result" and record.get("tool"):
            tool_names.add(str(record["tool"]))
    for tool in required_tools:
        checks.append(
            CheckResult(
                f"调用过工具 {tool}",
                tool in tool_names,
                "" if tool in tool_names else f"已见工具：{', '.join(sorted(tool_names)) or '无'}",
            )
        )
    return EvalReport("trace", checks)


# 默认的“验收工作区”简写。
evaluate = evaluate_workspace