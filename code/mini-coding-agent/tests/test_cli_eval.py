"""验收评测、演示入口与 CLI 的端到端离线测试。"""

from __future__ import annotations

import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mini_coding_agent import cli
from mini_coding_agent.eval import (
    check_file_contains,
    check_test_command,
    evaluate_trace,
    evaluate_workspace,
    load_task_spec,
)
from mini_coding_agent.session import Session
from mini_coding_agent.trace import TraceWriter

EXAMPLE_WORKSPACE = PROJECT_ROOT / "examples" / "workspace"


class EvalTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self._tmp.name) / "workspace"
        shutil.copytree(
            EXAMPLE_WORKSPACE,
            self.workspace,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_workspace_fails_before_fix_and_passes_after_fix(self):
        spec = load_task_spec()
        before = evaluate_workspace(self.workspace, spec)
        self.assertFalse(before.passed)
        self.assertTrue(any(not check.passed for check in before.checks))
        self.assertTrue(
            any("测试命令" in check.name and not check.passed for check in before.checks)
        )

        target = self.workspace / "calculator.py"
        content = target.read_text(encoding="utf-8").replace("return a - b", "return a + b")
        target.write_text(content, encoding="utf-8")

        after = evaluate_workspace(self.workspace, spec)
        self.assertTrue(after.passed)
        self.assertEqual(after.score, 1.0)
        self.assertEqual(after.task_id, "fix-add")
        self.assertTrue(after.to_dict()["passed"])

        self.assertTrue(check_file_contains(self.workspace, "calculator.py", "return a + b").passed)
        self.assertFalse(check_file_contains(self.workspace, "missing.py", "x").passed)
        self.assertTrue(check_test_command(self.workspace, "python3 test_calculator.py").passed)
        self.assertFalse(check_test_command(self.workspace, "rm -rf .").passed)

    def test_trace_evaluation_handles_missing_and_existing_files(self):
        missing = self.workspace / "no_trace.jsonl"
        report = evaluate_trace(missing)
        self.assertFalse(report.passed)
        self.assertEqual(len(report.checks), 1)

        trace_path = Path(self._tmp.name) / "trace.jsonl"
        trace = TraceWriter(trace_path)
        trace.emit("run_start")
        trace.emit("model_call")
        trace.emit("tool_result", tool="read")
        trace.emit("run_end")
        good = evaluate_trace(trace_path, required_tools=("read",))
        self.assertTrue(good.passed)
        bad = evaluate_trace(trace_path, required_events=("missing_event",))
        self.assertFalse(bad.passed)


class DemoAndCliTest(unittest.TestCase):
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

    def test_execute_demo_runs_full_loop_and_keeps_examples_untouched(self):
        original = (EXAMPLE_WORKSPACE / "calculator.py").read_text(encoding="utf-8")
        lines: list[str] = []
        report = cli.execute_demo(
            self.workspace,
            self.base / "session.jsonl",
            self.base / "trace.jsonl",
            output_fn=lines.append,
        )
        output = "\n".join(lines)
        self.assertTrue(report["ok"])
        self.assertEqual(report["run_result"].status, "completed")
        self.assertTrue(report["workspace_report"].passed)
        self.assertTrue(report["trace_report"].passed)
        self.assertIn("模拟审批：通过", output)
        self.assertIn("演示成功", output)
        self.assertIn("最后一条助手消息：修复完成", output)
        self.assertEqual(
            (EXAMPLE_WORKSPACE / "calculator.py").read_text(encoding="utf-8"), original
        )
        self.assertIn("return a + b", (self.workspace / "calculator.py").read_text(encoding="utf-8"))

        trace_path = self.base / "trace.jsonl"
        session_path = self.base / "session.jsonl"
        self.assertTrue(trace_path.exists())
        self.assertTrue(session_path.exists())
        records = TraceWriter.read(trace_path)
        self.assertTrue(any(r["event"] == "run_start" for r in records))
        restored = Session.load(session_path)
        self.assertIn("review", restored.branches())
        self.assertGreaterEqual(len(restored.nodes), 14)

    def test_run_demo_output_is_deterministic_and_offline(self):
        lines1: list[str] = []
        lines2: list[str] = []
        report1 = cli.run_demo(output_fn=lines1.append)
        report2 = cli.run_demo(output_fn=lines2.append)
        self.assertTrue(report1["ok"])
        self.assertTrue(report2["ok"])
        self.assertEqual(lines1, lines2)
        self.assertTrue(any(line.startswith("[1] Agent 开始工作") for line in lines1))
        self.assertIn("deepseek-flash", "\n".join(lines1))
        self.assertIn("演示成功", lines1[-1])

    def test_cli_run_and_resume(self):
        session_path = self.base / "cli_session.jsonl"
        trace_path = self.base / "cli_trace.jsonl"
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli.main(
                [
                    "run",
                    "--offline",
                    "--yes",
                    "--workspace",
                    str(self.workspace),
                    "--session",
                    str(session_path),
                    "--trace",
                    str(trace_path),
                    "--max-steps",
                    "10",
                ]
            )
        output = buffer.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("状态：completed", output)
        self.assertIn("修复完成", output)
        self.assertIn("deepseek-flash", output)
        self.assertTrue(session_path.exists())
        self.assertTrue(trace_path.exists())
        self.assertTrue(evaluate_workspace(self.workspace).passed)

        buffer2 = io.StringIO()
        with redirect_stdout(buffer2):
            code2 = cli.main(["resume", "--session", str(session_path)])
        self.assertEqual(code2, 0)
        self.assertIn("已恢复会话", buffer2.getvalue())
        self.assertIn("修复完成", buffer2.getvalue())

    def test_cli_rejects_missing_workspace_and_missing_session(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli.main(
                ["run", "--offline", "--workspace", str(self.base / "nope")]
            )
        self.assertEqual(code, 2)
        buffer2 = io.StringIO()
        with redirect_stdout(buffer2):
            code2 = cli.main(["resume", "--session", str(self.base / "missing.jsonl")])
        self.assertEqual(code2, 2)


if __name__ == "__main__":
    unittest.main()
