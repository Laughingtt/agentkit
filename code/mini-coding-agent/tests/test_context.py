"""上下文装配、预算与简单压缩的离线测试。"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mini_coding_agent.context import ContextManager
from mini_coding_agent.trace import estimate_messages_tokens, estimate_tokens


def make_history(count: int = 8) -> list[dict]:
    messages: list[dict] = [
        {"role": "user", "content": "修复 calculator.py 的 add 函数，修完后运行测试确认。"}
    ]
    for index in range(count):
        messages.append(
            {
                "role": "tool",
                "tool_call_id": f"c{index}",
                "name": "read",
                "content": json.dumps(
                    {"ok": index != 3, "path": f"file{index}.py", "content": "x" * 80, "error": "读不到" if index == 3 else None},
                    ensure_ascii=False,
                ),
            }
        )
    messages.append({"role": "assistant", "content": "最新进展：准备运行测试。"})
    return messages


class ContextTest(unittest.TestCase):
    def test_estimate_tokens_is_rough_and_deterministic(self):
        self.assertEqual(estimate_tokens(""), 0)
        self.assertEqual(estimate_tokens("abcd"), 1)
        self.assertEqual(estimate_tokens("你好"), 2)
        self.assertGreater(estimate_tokens("你好世界abcd"), estimate_tokens("hello"))
        messages = [{"role": "user", "content": "你好"}]
        self.assertGreater(estimate_messages_tokens(messages), estimate_tokens("你好"))

    def test_small_context_is_not_compacted(self):
        manager = ContextManager(max_tokens=5000, keep_recent=4)
        messages = [{"role": "user", "content": "你好"}, {"role": "assistant", "content": "在"}]
        prepared = manager.prepare("系统提示", messages)
        self.assertFalse(prepared.compacted)
        self.assertEqual(prepared.messages[0], {"role": "system", "content": "系统提示"})
        self.assertEqual(prepared.messages[1:], messages)
        self.assertEqual(prepared.dropped_messages, 0)
        self.assertIsNone(prepared.summary)
        self.assertEqual(prepared.final_tokens, prepared.original_tokens)

    def test_overflow_folds_old_messages_into_summary(self):
        messages = make_history()
        before = json.dumps(messages, ensure_ascii=False)
        manager = ContextManager(max_tokens=160, keep_recent=3, summary_max_chars=400)
        prepared = manager.assemble("你是编程助手。", messages, tools=[])

        self.assertTrue(prepared.compacted)
        self.assertLess(prepared.final_tokens, prepared.original_tokens)
        self.assertLessEqual(prepared.final_tokens, 160)
        self.assertEqual(prepared.messages[0]["role"], "system")
        self.assertIn("【上下文压缩摘要", prepared.messages[1]["content"])
        self.assertIn("calculator.py", prepared.messages[1]["content"])
        self.assertIn("失败记录", prepared.messages[1]["content"])
        self.assertEqual(prepared.messages[-1]["content"], "最新进展：准备运行测试。")
        self.assertGreater(prepared.dropped_messages, 0)
        self.assertIn("用户要求", prepared.summary or "")
        # 压缩不修改调用方传入的原始消息列表。
        self.assertEqual(json.dumps(messages, ensure_ascii=False), before)

    def test_single_huge_message_is_shrunk_to_fit(self):
        manager = ContextManager(max_tokens=100, keep_recent=2, summary_max_chars=100)
        messages = [{"role": "user", "content": "很长" * 500}]
        prepared = manager.prepare("S", messages)
        self.assertTrue(prepared.compacted)
        self.assertLessEqual(prepared.final_tokens, 100)
        self.assertIn("截短", prepared.messages[-1]["content"])
        self.assertEqual(prepared.dropped_messages, 0)

    def test_tool_failure_and_errors_are_preserved_in_summary(self):
        manager = ContextManager(max_tokens=200, keep_recent=2, summary_max_chars=500)
        messages = [
            {"role": "user", "content": "任务原点：不要停机，修配置。"},
            {
                "role": "tool",
                "name": "bash",
                "content": json.dumps({"ok": False, "error": "命令超时"}, ensure_ascii=False),
            },
            {"role": "assistant", "content": "x" * 900},
        ]
        prepared = manager.prepare("短", messages)
        self.assertTrue(prepared.compacted)
        summary = prepared.messages[1]["content"]
        self.assertIn("bash", summary)
        self.assertIn("命令超时", summary)
        self.assertIn("任务原点", summary)
        self.assertLessEqual(prepared.final_tokens, 200)


if __name__ == "__main__":
    unittest.main()
