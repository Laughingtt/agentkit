"""主循环集成测试：工具回填、权限、钩子、步数上限、上下文压缩、恢复。"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mini_coding_agent.cli import default_task
from mini_coding_agent.context import ContextManager
from mini_coding_agent.eval import evaluate_trace, evaluate_workspace, load_task_spec
from mini_coding_agent.hooks import AFTER_TOOL, BEFORE_TOOL, ERROR, Hooks
from mini_coding_agent.loop import AgentLoop
from mini_coding_agent.model import ModelError, ModelResponse, ToolCall, ToyModel
from mini_coding_agent.permissions import PermissionPolicy, auto_approve, auto_deny
from mini_coding_agent.sandbox import Sandbox
from mini_coding_agent.session import Session
from mini_coding_agent.trace import TraceWriter

EXAMPLE_WORKSPACE = PROJECT_ROOT / "examples" / "workspace"


class LoopTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.workspace = self.base / "workspace"
        shutil.copytree(
            EXAMPLE_WORKSPACE,
            self.workspace,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_full_calculator_task_end_to_end(self):
        session_path = self.base / "session.jsonl"
        trace_path = self.base / "trace.jsonl"
        hooks = Hooks()
        seen_tools: list[str] = []

        @hooks.on(AFTER_TOOL)
        def remember(event):
            seen_tools.append(event["tool"])
            return None

        loop = AgentLoop(
            ToyModel(),
            Sandbox(self.workspace, timeout=10),
            permissions=PermissionPolicy(),
            approver=auto_approve,
            context_manager=ContextManager(max_tokens=6000, keep_recent=12),
            session=Session(session_path),
            trace=TraceWriter(trace_path),
            hooks=hooks,
            max_steps=12,
        )
        result = loop.run(default_task())

        self.assertEqual(result.status, "completed")
        self.assertTrue(result.ok)
        self.assertEqual(result.steps, 5)
        self.assertEqual(result.tool_calls, 5)
        self.assertEqual(result.tool_errors, 0)
        self.assertGreater(result.tokens["total_tokens"], 0)
        self.assertIn("测试全部通过", result.final_text)
        self.assertEqual(seen_tools, ["find", "grep", "read", "edit", "bash"])

        spec = load_task_spec()
        self.assertTrue(evaluate_workspace(self.workspace, spec).passed)
        self.assertTrue(
            evaluate_trace(
                trace_path,
                required_tools=("find", "grep", "read", "edit", "bash"),
            ).passed
        )

        records = TraceWriter.read(trace_path)
        events = [r["event"] for r in records]
        self.assertEqual(events[0], "run_start")
        self.assertEqual(events[-1], "run_end")
        for name in ("step_start", "model_call", "permission_decision", "tool_result", "hook"):
            self.assertIn(name, events)
        permissions = [r for r in records if r["event"] == "permission_decision"]
        asked = [r for r in permissions if r["asked"]]
        self.assertEqual(len(asked), 2)
        self.assertTrue(all(r["approved"] for r in asked))
        self.assertEqual(records[-1]["status"], "completed")
        self.assertEqual(records[-1]["tokens"]["total_tokens"], result.tokens["total_tokens"])

        restored = Session.load(session_path)
        messages = restored.messages()
        self.assertEqual(len(messages), 11)
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[-1]["role"], "assistant")
        self.assertEqual(len(restored.nodes), 12)  # meta 根节点 + 11 条消息
        self.assertEqual(restored.path_to()[0]["type"], "meta")

    def test_permission_denial_is_fed_back_to_model(self):
        session = Session()
        trace = TraceWriter()
        model = ToyModel(
            script=[
                ModelResponse(
                    text="尝试写文件",
                    tool_calls=[ToolCall("c1", "write", {"path": "out.txt", "content": "hi"})],
                ),
                ModelResponse(text="写文件被拒绝，任务结束。"),
            ]
        )
        loop = AgentLoop(
            model,
            Sandbox(self.workspace),
            approver=auto_deny,
            session=session,
            trace=trace,
        )
        result = loop.run("创建 out.txt")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.tool_calls, 1)
        self.assertEqual(result.tool_errors, 1)
        self.assertFalse((self.workspace / "out.txt").exists())
        tool_message = [m for m in session.messages() if m["role"] == "tool"][0]
        payload = json.loads(tool_message["content"])
        self.assertFalse(payload["ok"])
        self.assertIn("权限未通过", payload["error"])
        denied = [r for r in trace.records if r.get("event") == "permission_decision"][0]
        self.assertTrue(denied["asked"])
        self.assertFalse(denied["approved"])
        self.assertFalse(denied["allowed"])
        denied_result = [r for r in trace.records if r.get("event") == "tool_result"][0]
        self.assertTrue(denied_result["denied"])

    def test_before_tool_hook_can_block_execution(self):
        hooks = Hooks()

        @hooks.on(BEFORE_TOOL)
        def block_write(event):
            if event["tool"] == "write":
                return "block", "演示钩子禁止写文件"
            return None

        session = Session()
        trace = TraceWriter()
        model = ToyModel(
            script=[
                ModelResponse(
                    tool_calls=[ToolCall("c1", "write", {"path": "hook.txt", "content": "x"})]
                ),
                ModelResponse(text="钩子拦下后结束。"),
            ]
        )
        loop = AgentLoop(
            model,
            Sandbox(self.workspace),
            approver=auto_approve,
            hooks=hooks,
            session=session,
            trace=trace,
        )
        result = loop.run("写文件")

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.tool_errors, 1)
        self.assertFalse((self.workspace / "hook.txt").exists())
        tool_message = [m for m in session.messages() if m["role"] == "tool"][0]
        self.assertIn("钩子拦截", tool_message["content"])
        self.assertTrue(any(r["event"] == "hook" and r.get("blocked") for r in trace.records))
        self.assertFalse(any(r["event"] == "permission_decision" for r in trace.records))

    def test_unknown_tool_returns_error_and_loop_continues(self):
        trace = TraceWriter()
        model = ToyModel(
            script=[
                ModelResponse(tool_calls=[ToolCall("c1", "nope", {})]),
                ModelResponse(text="收到未知工具错误，结束。"),
            ]
        )
        loop = AgentLoop(
            model,
            Sandbox(self.workspace),
            approver=auto_approve,
            trace=trace,
        )
        result = loop.run("调用不存在的工具")
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.tool_errors, 1)
        self.assertIn("未知工具", result.final_text + json.dumps(trace.records, ensure_ascii=False))

    def test_max_steps_stops_loop(self):
        session = Session()
        trace = TraceWriter()
        model = ToyModel(
            script=[
                ModelResponse(tool_calls=[ToolCall(f"c{i}", "read", {"path": "calculator.py"})])
                for i in range(3)
            ]
        )
        loop = AgentLoop(
            model,
            Sandbox(self.workspace),
            approver=auto_approve,
            session=session,
            trace=trace,
            max_steps=2,
        )
        result = loop.run("一直读文件")
        self.assertEqual(result.status, "max_steps")
        self.assertEqual(result.steps, 2)
        self.assertEqual(result.tool_calls, 2)
        self.assertIn("最大步数", result.error or "")
        self.assertEqual(trace.records[-1]["status"], "max_steps")

    def test_model_error_is_captured_and_traced(self):
        class BrokenModel:
            model_name = "deepseek-flash"

            def generate(self, messages, tools):
                raise ModelError("模拟接口超时")

        hooks = Hooks()
        errors: list[str] = []
        hooks.on(ERROR, lambda event: errors.append(event["error"]))
        trace = TraceWriter()
        loop = AgentLoop(
            BrokenModel(),
            Sandbox(self.workspace),
            trace=trace,
            hooks=hooks,
        )
        result = loop.run("随便一个任务")
        self.assertEqual(result.status, "error")
        self.assertEqual(result.steps, 1)
        self.assertIn("模拟接口超时", result.error or "")
        self.assertEqual(errors, ["模拟接口超时"])
        model_calls = [r for r in trace.records if r["event"] == "model_call"]
        self.assertIn("模拟接口超时", model_calls[0]["error"])
        self.assertEqual(trace.records[-1]["event"], "run_end")
        self.assertIn("模拟接口超时", trace.records[-1]["error"])

    def test_context_compaction_event_is_traced(self):
        (self.workspace / "big.txt").write_text("字" * 600, encoding="utf-8")
        trace = TraceWriter()
        model = ToyModel(
            script=[
                ModelResponse(tool_calls=[ToolCall("c1", "read", {"path": "big.txt"})]),
                ModelResponse(text="读完了。"),
            ]
        )
        loop = AgentLoop(
            model,
            Sandbox(self.workspace),
            approver=auto_approve,
            context_manager=ContextManager(max_tokens=80, keep_recent=1),
            trace=trace,
            system_prompt="助手",
        )
        result = loop.run("读取 big.txt")
        self.assertEqual(result.status, "completed")
        compacted = [r for r in trace.records if r["event"] == "context_compacted"]
        self.assertTrue(compacted)
        self.assertGreater(compacted[0]["original_tokens"], compacted[0]["final_tokens"])
        self.assertLessEqual(compacted[0]["final_tokens"], 80)

    def test_resume_session_and_continue(self):
        session_path = self.base / "resume.jsonl"
        first_model = ToyModel(
            script=[
                ModelResponse(tool_calls=[ToolCall("c1", "read", {"path": "calculator.py"})]),
                ModelResponse(text="第一轮完成。"),
            ]
        )
        first = AgentLoop(
            first_model,
            Sandbox(self.workspace),
            approver=auto_approve,
            session=Session(session_path),
        )
        result1 = first.run("第一轮：读取文件")
        self.assertTrue(result1.ok)

        restored = Session.load(session_path)
        second_model = ToyModel(script=[ModelResponse(text="第二轮完成。")])
        second = AgentLoop(
            second_model,
            Sandbox(self.workspace),
            approver=auto_approve,
            session=restored,
        )
        result2 = second.run("第二轮：继续")
        self.assertTrue(result2.ok)
        self.assertEqual(result2.steps, 1)
        messages = restored.messages()
        roles = [m["role"] for m in messages]
        self.assertEqual(roles, ["user", "assistant", "tool", "assistant", "user", "assistant"])
        self.assertEqual(messages[-2]["content"], "第二轮：继续")
        self.assertEqual(messages[-1]["content"], "第二轮完成。")
        self.assertEqual(len(Session.load(session_path).messages()), 6)

    def test_model_can_report_tool_failure_from_bash(self):
        (self.workspace / "bool_test.py").write_text(
            "raise SystemExit(2)\n", encoding="utf-8"
        )
        trace = TraceWriter()
        model = ToyModel(
            script=[
                ModelResponse(
                    text="跑一个会失败的命令",
                    tool_calls=[ToolCall("c1", "bash", {"command": "python3 bool_test.py"})],
                ),
                ModelResponse(text="命令失败，收到了错误输出。"),
            ]
        )
        loop = AgentLoop(
            model,
            Sandbox(self.workspace),
            approver=auto_approve,
            trace=trace,
        )
        result = loop.run("运行失败命令")
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.tool_errors, 1)
        tool_result = [r for r in trace.records if r["event"] == "tool_result"][0]
        self.assertFalse(tool_result["ok"])
        self.assertIn("退出码", tool_result["error"])


if __name__ == "__main__":
    unittest.main()
