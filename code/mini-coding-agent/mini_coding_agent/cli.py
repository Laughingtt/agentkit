# runnable: yes
# depends: 无（Python 3.10+ 标准库：argparse / json / shutil / tempfile）
# usage: 在 code/mini-coding-agent 下运行 python3 -m mini_coding_agent.cli [demo|run|resume]
"""命令行入口：一键离线演示（demo）、运行任务（run）、恢复会话（resume）。"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

from .context import ContextManager
from .eval import (
    evaluate_trace,
    evaluate_workspace,
    load_task_spec,
)
from .hooks import AFTER_TOOL, Hooks
from .loop import AgentLoop
from .model import (
    DEFAULT_MODEL,
    ModelError,
    build_model,
    model_label,
)
from .permissions import PermissionPolicy, auto_approve, interactive_approver
from .sandbox import Sandbox
from .session import Session
from .trace import TraceWriter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXAMPLES_DIR = PROJECT_ROOT / "examples"
EXAMPLE_WORKSPACE = EXAMPLES_DIR / "workspace"
DEFAULT_TASK_FILE = EXAMPLES_DIR / "task.json"
DEFAULT_OFFLINE_TASK = (
    "修复 calculator.py 中的 add 函数：它现在错误地返回 a - b，"
    "应改为返回 a + b，然后运行测试确认。"
)


def default_task() -> str:
    """从 examples/task.json 读取默认任务；读不到时退回内置文案。"""
    try:
        spec = load_task_spec(DEFAULT_TASK_FILE)
        task = spec.get("task")
        if isinstance(task, str) and task.strip():
            return task
    except (OSError, ValueError):
        pass
    return DEFAULT_OFFLINE_TASK


# ---- 离线演示 ---------------------------------------------------------


def _summarize_args(arguments: dict[str, Any]) -> str:
    text = json.dumps(arguments, ensure_ascii=False, sort_keys=True)
    if len(text) > 90:
        text = text[:87] + "…"
    return text


def _summarize_tool_result(tool: str, result: dict[str, Any]) -> str:
    if not result.get("ok", True):
        reason = result.get("error") or result.get("stderr") or "执行失败"
        return "失败：" + str(reason).splitlines()[0][:100]
    if tool == "find":
        files = result.get("files") or []
        shown = "、".join(files[:5]) + (" 等" if len(files) > 5 else "")
        return f"找到 {result.get('count', len(files))} 个文件：{shown or '（无）'}"
    if tool == "grep":
        matches = result.get("matches") or []
        shown = "、".join(
            f"{m.get('path')}:{m.get('line')}" for m in matches[:5]
        )
        return f"找到 {result.get('count', len(matches))} 处匹配：{shown or '（无）'}"
    if tool == "read":
        return f"读取 {result.get('path')}：共 {result.get('total_lines', 0)} 行"
    if tool == "edit":
        return (
            f"修改 {result.get('path')}：替换 {result.get('replacements', 0)} 处文本"
        )
    if tool == "write":
        state = "新建" if result.get("created") else "覆盖"
        return f"{state} {result.get('path')}：{result.get('written_chars', 0)} 字符"
    if tool == "bash":
        stdout = str(result.get("stdout", "")).strip()
        stderr = str(result.get("stderr", "")).strip()
        # 测试框架常把结果写到 stderr，优先看 stdout，没有再看 stderr 的最后一行。
        source = stdout or stderr
        lines = [line.strip() for line in source.splitlines() if line.strip()]
        tail = lines[-1] if lines else "（无输出）"
        return (
            f"命令 `{result.get('command')}` 退出码 {result.get('returncode')}；"
            f"输出末尾：{tail[:120]}"
        )
    return "完成"


def _print_timeline(records: list[dict[str, Any]], output_fn: Callable[[str], None]) -> None:
    for record in records:
        event = record.get("event")
        if event == "context_compacted":
            output_fn(
                f"  [上下文压缩] 第 {record.get('step')} 步："
                f"估算 token 从 {record.get('original_tokens')} "
                f"压到 {record.get('final_tokens')}"
            )
        elif event == "model_call":
            step = record.get("step")
            calls = record.get("tool_calls") or []
            text = str(record.get("text") or "").strip()
            if record.get("error"):
                output_fn(f"  第 {step} 步 · 模型调用失败：{record['error']}")
            elif calls:
                call_text = "；".join(
                    f"{call.get('name')}({_summarize_args(call.get('arguments') or {})})"
                    for call in calls
                )
                output_fn(f"  第 {step} 步 · 模型说：{text}")
                output_fn(f"            提议调用：{call_text}")
            else:
                output_fn(f"  第 {step} 步 · 模型给出最终回答：{text}")
        elif event == "permission_decision":
            verdict = record.get("verdict")
            if record.get("asked"):
                decision = "模拟审批：通过" if record.get("approved") else "审批：拒绝"
                output_fn(
                    f"    · 权限：{record.get('tool')} → {verdict}（{decision}）"
                )
            else:
                decision = "放行" if record.get("allowed") else "拦下"
                output_fn(
                    f"    · 权限：{record.get('tool')} → {verdict}（{decision}）"
                )
        elif event == "tool_result":
            result = record.get("result") or {}
            mark = "成功" if record.get("ok", True) else "失败"
            summary = _summarize_tool_result(str(record.get("tool")), result)
            output_fn(f"    · 工具 {record.get('tool')} {mark}：{summary}")


def execute_demo(
    workspace: str | Path,
    session_path: str | Path,
    trace_path: str | Path,
    *,
    output_fn: Callable[[str], None] = print,
) -> dict[str, Any]:
    """在指定工作区跑一次完整离线演示，并把过程打印成中文时间线。"""
    workspace_path = Path(workspace)
    session_file = Path(session_path)
    trace_file = Path(trace_path)
    task = default_task()

    output_fn("===== mini coding agent 离线演示 =====")
    output_fn(f"任务：{task}")
    output_fn(f"模型：{model_label(build_model('offline', model_name=DEFAULT_MODEL))}")
    output_fn("工作区：examples/workspace 的临时副本（不会改动仓库里的示例文件）")
    output_fn("")

    hooks = Hooks()
    hook_events: list[str] = []

    @hooks.on(AFTER_TOOL)
    def remember_tool(event: dict[str, Any]) -> None:
        # 演示“工具执行后”钩子：只做观察和记录，不改模型决定。
        hook_events.append(str(event.get("tool")))
        return None

    session = Session(session_file)
    trace = TraceWriter(trace_file)
    model = build_model("offline", model_name=DEFAULT_MODEL)
    sandbox = Sandbox(workspace_path, timeout=10.0)
    loop = AgentLoop(
        model,
        sandbox,
        permissions=PermissionPolicy(),
        approver=auto_approve,
        context_manager=ContextManager(max_tokens=6000, keep_recent=12),
        session=session,
        trace=trace,
        hooks=hooks,
        max_steps=12,
    )

    output_fn("[1] Agent 开始工作（每一步来自 trace 记录，按时间顺序展示）")
    run_result = loop.run(task)
    _print_timeline(trace.records, output_fn)
    output_fn("")

    output_fn("[2] 最终回答")
    output_fn(f"  {run_result.final_text}")
    output_fn("")

    output_fn("[3] 验收与评测")
    spec = load_task_spec(DEFAULT_TASK_FILE)
    workspace_report = evaluate_workspace(workspace_path, spec)
    trace_report = evaluate_trace(
        trace_file,
        required_tools=("find", "grep", "read", "edit", "bash"),
    )
    for line in workspace_report.lines():
        output_fn("  " + line)
    for line in trace_report.lines():
        output_fn("  " + line)
    output_fn("")

    output_fn("[4] 保存并恢复会话")
    session.save()
    restored = Session.load(session_file)
    recovered = restored.messages()
    last_assistant = next(
        (m.get("content", "") for m in reversed(recovered) if m.get("role") == "assistant"),
        "",
    )
    output_fn(
        f"  从 JSONL 重新加载：{len(restored.nodes)} 个节点，"
        f"恢复出 {len(recovered)} 条消息。"
    )
    output_fn(f"  最后一条助手消息：{str(last_assistant)[:80]}")
    original_leaf = restored.current_id
    assert original_leaf is not None
    restored.fork(name="review")
    restored.append_message("user", "复核分支：人工确认测试通过。")
    review_leaf = restored.current_id
    switched_leaf = restored.switch_branch("review")
    # 切回原路径，不改变演示结果。
    restored.switch_to(original_leaf)
    output_fn(
        "  分叉演示：创建 review 分支、写入复核消息、按名字切回；"
        f"再切回原路径后仍有 {len(restored.messages())} 条消息"
        f"（分支末端 {str(review_leaf)[-4:]}，切换校验={'一致' if switched_leaf == review_leaf else '异常'}）。"
    )
    output_fn("")

    output_fn("[5] trace 与 hooks 摘要")
    output_fn(
        f"  trace 共 {len(trace.records)} 条事件；"
        f"模型调用 {run_result.steps} 次，工具调用 {run_result.tool_calls} 次，"
        f"工具失败 {run_result.tool_errors} 次。"
    )
    output_fn(
        f"  after_tool 钩子触发 {len(hook_events)} 次；"
        "trace 已写入临时 JSONL 文件（演示结束自动清理）。"
    )
    output_fn("")

    ok = (
        run_result.ok
        and workspace_report.passed
        and trace_report.passed
        and len(recovered) > 0
        and switched_leaf == review_leaf
    )
    if ok:
        output_fn("演示成功：读文件 → 搜索 → 改文件 → 跑测试 → trace → 会话恢复，全部完成。")
    else:
        output_fn("演示未通过：请检查上面的失败项。")

    return {
        "ok": ok,
        "run_result": run_result,
        "workspace_report": workspace_report,
        "trace_report": trace_report,
        "trace_records": list(trace.records),
        "recovered_messages": recovered,
        "node_count": len(restored.nodes),
    }


def run_demo(*, output_fn: Callable[[str], None] = print) -> dict[str, Any]:
    """复制 examples/workspace 到临时目录后跑完整演示，结束后自动清理。"""
    if not EXAMPLE_WORKSPACE.is_dir():
        raise FileNotFoundError(f"找不到示例工作区：{EXAMPLE_WORKSPACE}")
    with tempfile.TemporaryDirectory(prefix="mini_coding_agent_demo_") as tmp:
        tmp_path = Path(tmp)
        workspace = tmp_path / "workspace"
        shutil.copytree(
            EXAMPLE_WORKSPACE,
            workspace,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        return execute_demo(
            workspace,
            tmp_path / "session.jsonl",
            tmp_path / "trace.jsonl",
            output_fn=output_fn,
        )


# ---- 命令行参数与子命令 -------------------------------------------------


def _add_model_flags(parser: argparse.ArgumentParser) -> None:
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--offline", action="store_true", help="强制使用离线 ToyModel")
    group.add_argument("--live", action="store_true", help="强制使用真实 HTTP 接口（需环境变量）")
    parser.add_argument("--model", default=None, help="覆盖模型名；未指定时读取环境变量，默认 deepseek-flash")


def _mode_from_args(args: argparse.Namespace) -> str:
    if getattr(args, "offline", False):
        return "offline"
    if getattr(args, "live", False):
        return "live"
    return "auto"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m mini_coding_agent.cli",
        description="一个离线可运行的教学版 mini coding agent。",
    )
    subparsers = parser.add_subparsers(dest="command")

    demo_parser = subparsers.add_parser("demo", help="离线演示一次完整任务（默认命令）")
    demo_parser.set_defaults(func=_cmd_demo)

    run_parser = subparsers.add_parser("run", help="在指定工作区运行一个任务")
    run_parser.add_argument("--task", default=None, help="任务描述；默认使用示例修复任务")
    run_parser.add_argument("--workspace", default=".", help="工作区目录，默认当前目录")
    run_parser.add_argument("--session", default=None, help="会话 JSONL 文件路径（可选）")
    run_parser.add_argument("--trace", default=None, help="trace JSONL 文件路径（可选）")
    run_parser.add_argument("--max-steps", type=int, default=12, help="最大步数，默认 12")
    run_parser.add_argument("--yes", action="store_true", help="自动同意所有 ask 审批（离线演示常用）")
    _add_model_flags(run_parser)
    run_parser.set_defaults(func=_cmd_run)

    resume_parser = subparsers.add_parser("resume", help="查看或继续一个已保存的会话")
    resume_parser.add_argument("--session", required=True, help="要恢复的会话 JSONL 文件")
    resume_parser.add_argument("--branch", default=None, help="可选：先切换到某个命名分支")
    resume_parser.add_argument("--task", default=None, help="继续执行的新任务；不填只查看历史")
    resume_parser.add_argument("--workspace", default=".", help="工作区目录，默认当前目录")
    resume_parser.add_argument("--trace", default=None, help="继续运行时追加写入的 trace 文件")
    resume_parser.add_argument("--max-steps", type=int, default=12, help="最大步数，默认 12")
    resume_parser.add_argument("--yes", action="store_true", help="自动同意所有 ask 审批")
    _add_model_flags(resume_parser)
    resume_parser.set_defaults(func=_cmd_resume)

    return parser


def _cmd_demo(args: argparse.Namespace) -> int:
    report = run_demo()
    return 0 if report["ok"] else 1


def _make_model(args: argparse.Namespace):
    try:
        model = build_model(_mode_from_args(args), model_name=args.model)
    except ModelError as exc:
        print(f"无法创建模型：{exc}", file=sys.stderr)
        return None
    return model


def _cmd_run(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace)
    if not workspace.is_dir():
        print(f"工作区不存在或不是目录：{workspace}", file=sys.stderr)
        return 2
    model = _make_model(args)
    if model is None:
        return 2
    task = args.task or default_task()
    session = Session(args.session) if args.session else Session()
    trace = TraceWriter(args.trace) if args.trace else TraceWriter()
    approver = auto_approve if args.yes else interactive_approver()
    print(f"模型：{model_label(model)}")
    print(f"工作区：{workspace.resolve()}")
    print(f"任务：{task}")
    print("-" * 60)
    try:
        loop = AgentLoop(
            model,
            Sandbox(workspace),
            permissions=PermissionPolicy(),
            approver=approver,
            context_manager=ContextManager(max_tokens=6000, keep_recent=12),
            session=session,
            trace=trace,
            max_steps=args.max_steps,
        )
        result = loop.run(task)
    except (OSError, ValueError) as exc:
        print(f"运行失败：{exc}", file=sys.stderr)
        return 2
    print("-" * 60)
    print(f"状态：{result.status}")
    print(f"步数：{result.steps}，工具调用：{result.tool_calls}，工具失败：{result.tool_errors}")
    print(f"回答：{result.final_text}")
    if result.error:
        print(f"错误：{result.error}")
    if args.session:
        session.save()
        print(f"会话已保存：{args.session}")
    if args.trace:
        print(f"trace 已保存：{args.trace}")
    return 0 if result.ok else 1


def _cmd_resume(args: argparse.Namespace) -> int:
    try:
        session = Session.load(args.session)
    except (OSError, ValueError, KeyError) as exc:
        print(f"无法加载会话：{exc}", file=sys.stderr)
        return 2
    if args.branch:
        try:
            session.switch_branch(args.branch)
        except KeyError as exc:
            print(f"无法切换分支：{exc}", file=sys.stderr)
            return 2

    messages = session.messages()
    print(f"已恢复会话：{args.session}")
    print(f"当前节点：{session.current_id}，节点总数：{len(session.nodes)}")
    branches = session.branches()
    if branches:
        print("分支：" + "、".join(sorted(branches)))
    print(f"当前路径消息数：{len(messages)}")
    for index, message in enumerate(messages, 1):
        content = " ".join(str(message.get("content", "")).split())
        print(f"  {index:02d}. {message.get('role')}: {content[:80]}")

    if not args.task:
        return 0

    workspace = Path(args.workspace)
    if not workspace.is_dir():
        print(f"工作区不存在或不是目录：{workspace}", file=sys.stderr)
        return 2
    model = _make_model(args)
    if model is None:
        return 2
    trace = TraceWriter(args.trace) if args.trace else TraceWriter()
    approver = auto_approve if args.yes else interactive_approver()
    print("-" * 60)
    print(f"继续执行任务：{args.task}")
    try:
        loop = AgentLoop(
            model,
            Sandbox(workspace),
            permissions=PermissionPolicy(),
            approver=approver,
            context_manager=ContextManager(max_tokens=6000, keep_recent=12),
            session=session,
            trace=trace,
            max_steps=args.max_steps,
        )
        result = loop.run(args.task)
    except (OSError, ValueError) as exc:
        print(f"运行失败：{exc}", file=sys.stderr)
        return 2
    print("-" * 60)
    print(f"状态：{result.status}")
    print(f"回答：{result.final_text}")
    if args.trace:
        print(f"trace 已保存：{args.trace}")
    return 0 if result.ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        # 不带子命令时默认运行离线演示，降低第一次上手的门槛。
        return _cmd_demo(argparse.Namespace())
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        print("\n已中断。", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())