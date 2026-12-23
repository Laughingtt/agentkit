"""生命周期钩子与 JSONL trace 的离线测试。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mini_coding_agent.hooks import (
    AFTER_TOOL,
    BEFORE_TOOL,
    BLOCK,
    Hooks,
)
from mini_coding_agent.trace import TraceWriter, estimate_tokens


class HooksTest(unittest.TestCase):
    def test_callbacks_run_in_order_and_can_block(self):
        hooks = Hooks()
        seen: list[str] = []

        @hooks.on(BEFORE_TOOL)
        def first(event):
            seen.append("first")
            return None

        def second(event):
            seen.append("second")
            return (BLOCK, "第二条规则拦下")

        hooks.on(BEFORE_TOOL, second)

        @hooks.on(BEFORE_TOOL)
        def third(event):
            seen.append("third")
            return None

        outcome = hooks.fire(BEFORE_TOOL, {"tool": "read"})
        self.assertTrue(outcome.blocked)
        self.assertEqual(outcome.reason, "第二条规则拦下")
        self.assertEqual(seen, ["first", "second"])
        self.assertEqual([item["decision"] for item in outcome.fired], ["pass", "block"])

    def test_dict_result_and_after_tool_event(self):
        hooks = Hooks()
        hooks.on(AFTER_TOOL, lambda event: {"decision": "block", "reason": "提醒"})
        outcome = hooks.fire(AFTER_TOOL, {"tool": "edit"})
        self.assertTrue(outcome.blocked)
        self.assertEqual(outcome.reason, "提醒")

    def test_callback_exception_or_bad_return_blocks_safely(self):
        hooks = Hooks()

        def broken(event):
            raise RuntimeError("坏了")

        hooks.on(BEFORE_TOOL, broken)
        outcome = hooks.fire(BEFORE_TOOL, {})
        self.assertTrue(outcome.blocked)
        self.assertIn("执行出错", outcome.reason)
        self.assertEqual(outcome.fired[0]["decision"], "error")

        bad = Hooks()
        bad.on(BEFORE_TOOL, lambda event: "strange")
        outcome2 = bad.fire(BEFORE_TOOL, {})
        self.assertTrue(outcome2.blocked)
        self.assertIn("不认识的钩子返回值", outcome2.reason)

    def test_unknown_event_rejected_at_registration(self):
        hooks = Hooks()
        with self.assertRaises(ValueError):
            hooks.on("no_such_event", lambda event: None)
        with self.assertRaises(ValueError):
            hooks.fire("no_such_event", {})


class TraceTest(unittest.TestCase):
    def test_trace_writes_jsonl_with_required_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "trace.jsonl"
            writer = TraceWriter(path, run_id="run-1", clock=lambda: "2026-01-01T00:00:00Z")
            first = writer.emit("run_start", model="deepseek-flash", task="demo")
            second = writer.emit(
                "model_call",
                duration_ms=12.345,
                tokens={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                error=None,
                step=1,
            )
            third = writer.emit("tool_result", duration_ms=0, error="炸了", tool="bash")

            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 3)
            records = [json.loads(line) for line in lines]
            self.assertEqual(records[0], first)
            self.assertEqual(records[1], second)
            self.assertEqual(records[2], third)
            self.assertEqual([r["seq"] for r in records], [1, 2, 3])
            self.assertEqual(records[0]["time"], "2026-01-01T00:00:00Z")
            self.assertEqual(records[1]["duration_ms"], 12.35)
            self.assertEqual(records[1]["tokens"]["total_tokens"], 15)
            self.assertEqual(records[2]["error"], "炸了")
            self.assertEqual(records[0]["run_id"], "run-1")
            self.assertEqual(TraceWriter.read(path), records)

    def test_read_missing_and_corrupted_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.jsonl"
            self.assertEqual(TraceWriter.read(missing), [])
            bad = Path(tmp) / "bad.jsonl"
            bad.write_text('{"event":"ok"}\nnot-json\n', encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                TraceWriter.read(bad)
            self.assertIn("第 2 行", str(ctx.exception))

    def test_estimate_tokens_consistency(self):
        self.assertEqual(estimate_tokens(""), 0)
        self.assertEqual(estimate_tokens("abcdefgh"), 2)
        self.assertEqual(estimate_tokens("中文"), 2)


if __name__ == "__main__":
    unittest.main()
