"""模型适配层：ToyModel 确定性、可选 API 配置与响应解析（不联网）。"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mini_coding_agent.model import (
    DEFAULT_MODEL,
    ChatCompletionsModel,
    ModelError,
    ModelResponse,
    ToolCall,
    ToyModel,
    _messages_for_api,
    build_model,
    model_label,
    parse_chat_completion,
)


class ToyModelTest(unittest.TestCase):
    def test_scripted_responses_and_usage(self):
        model = ToyModel(
            script=[
                {
                    "text": "先读文件",
                    "tool_calls": [{"id": "c1", "name": "read", "arguments": {"path": "a.py"}}],
                },
                ModelResponse(text="完成"),
            ]
        )
        messages = [{"role": "user", "content": "读 a.py"}]
        first = model.generate(messages, [])
        self.assertEqual(first.text, "先读文件")
        self.assertEqual(first.tool_calls[0].name, "read")
        self.assertEqual(first.tool_calls[0].arguments, {"path": "a.py"})
        self.assertEqual(first.stop_reason, "tool_calls")
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            self.assertIn(key, first.usage)
            self.assertGreaterEqual(first.usage[key], 0)

        second = model.generate(messages, [])
        self.assertEqual(second.text, "完成")
        self.assertEqual(second.tool_calls, [])
        exhausted = model.generate(messages, [])
        self.assertIn("播放完", exhausted.text)

    def test_default_calculator_script_follows_tool_history(self):
        model = ToyModel()
        messages = [{"role": "user", "content": "修复 calculator.py 的 add 函数并运行测试"}]

        r1 = model.generate(messages, [])
        self.assertEqual([c.name for c in r1.tool_calls], ["find", "grep"])
        messages.append({"role": "assistant", "content": r1.text, "tool_calls": [c.to_dict() for c in r1.tool_calls]})
        messages.append({"role": "tool", "name": "find", "content": json.dumps({"ok": True})})
        messages.append({"role": "tool", "name": "grep", "content": json.dumps({"ok": True})})

        r2 = model.generate(messages, [])
        self.assertEqual([c.name for c in r2.tool_calls], ["read"])
        messages.append({"role": "tool", "name": "read", "content": json.dumps({"ok": True})})

        r3 = model.generate(messages, [])
        self.assertEqual(r3.tool_calls[0].name, "edit")
        self.assertEqual(r3.tool_calls[0].arguments["old_text"], "return a - b")
        messages.append({"role": "tool", "name": "edit", "content": json.dumps({"ok": True})})

        r4 = model.generate(messages, [])
        self.assertEqual(r4.tool_calls[0].name, "bash")
        messages.append(
            {
                "role": "tool",
                "name": "bash",
                "content": json.dumps({"ok": True, "returncode": 0}),
            }
        )
        final = model.generate(messages, [])
        self.assertEqual(final.tool_calls, [])
        self.assertIn("测试全部通过", final.text)

    def test_default_model_is_deterministic_and_handles_other_tasks(self):
        model = ToyModel()
        messages = [{"role": "user", "content": "帮我写一首诗"}]
        first = model.generate(messages, [])
        second = ToyModel().generate(messages, [])
        self.assertEqual((first.text, first.tool_calls), (second.text, second.tool_calls))
        self.assertIn("离线 ToyModel", first.text)
        self.assertEqual(first.tool_calls, [])
        self.assertEqual(DEFAULT_MODEL, "deepseek-flash")


class ModelConfigTest(unittest.TestCase):
    def test_build_model_offline_by_default_and_auto(self):
        offline = build_model("offline", env={})
        self.assertIsInstance(offline, ToyModel)
        self.assertEqual(offline.model_name, "deepseek-flash")
        self.assertEqual(offline.kind, "offline")

        auto_offline = build_model("auto", env={})
        self.assertIsInstance(auto_offline, ToyModel)

        with self.assertRaises(ModelError):
            build_model("live", env={})
        with self.assertRaises(ValueError):
            build_model("bad-mode", env={})

    def test_build_model_live_from_env_does_not_call_network(self):
        env = {
            "MINI_AGENT_API_BASE": "https://api.invalid/v1",
            "MINI_AGENT_API_KEY": "test-key-not-real",
            "MINI_AGENT_MODEL": "deepseek-flash",
        }
        model = build_model("auto", env=env)
        self.assertIsInstance(model, ChatCompletionsModel)
        self.assertEqual(model.model_name, "deepseek-flash")
        self.assertEqual(model.endpoint, "https://api.invalid/v1/chat/completions")
        self.assertEqual(model.kind, "api")
        self.assertIn("真实接口", model_label(model))

        only_base = build_model("auto", env={"MINI_AGENT_API_BASE": "https://api.invalid/v1"})
        self.assertIsInstance(only_base, ToyModel)
        with self.assertRaises(ModelError):
            build_model("live", env={"MINI_AGENT_API_BASE": "https://api.invalid/v1"})

    def test_messages_for_api_conversion(self):
        converted = _messages_for_api(
            [
                {"role": "system", "content": "系统"},
                {"role": "user", "content": "任务"},
                {
                    "role": "assistant",
                    "content": "调用工具",
                    "tool_calls": [{"id": "c1", "name": "read", "arguments": {"path": "a.py"}}],
                },
                {"role": "tool", "tool_call_id": "c1", "name": "read", "content": '{"ok": true}'},
            ]
        )
        self.assertEqual(converted[0], {"role": "system", "content": "系统"})
        assistant = converted[2]
        self.assertEqual(assistant["role"], "assistant")
        call = assistant["tool_calls"][0]
        self.assertEqual(call["type"], "function")
        self.assertEqual(call["function"]["name"], "read")
        self.assertEqual(json.loads(call["function"]["arguments"]), {"path": "a.py"})
        self.assertEqual(converted[3]["role"], "tool")
        self.assertEqual(converted[3]["tool_call_id"], "c1")

    def test_parse_chat_completion_and_malformed_responses(self):
        response = parse_chat_completion(
            {
                "choices": [
                    {
                        "message": {
                            "content": "来读文件",
                            "tool_calls": [
                                {
                                    "id": "t1",
                                    "type": "function",
                                    "function": {"name": "read", "arguments": '{"path": "a.py"}'},
                                }
                            ],
                        },
                        "finish_reason": "tool_calls",
                    }
                ],
                "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18},
            },
            [{"role": "user", "content": "x"}],
        )
        self.assertEqual(response.text, "来读文件")
        self.assertEqual(response.tool_calls[0].arguments, {"path": "a.py"})
        self.assertEqual(response.usage["total_tokens"], 18)

        bad_cases = [
            None,
            {},
            {"choices": []},
            {"choices": [{"message": {"tool_calls": [{"function": {"name": "read", "arguments": "{bad"}}]}}]},
            {"choices": [{"message": {"tool_calls": [{"function": {"name": "read", "arguments": "[1,2]"}}]}}]},
        ]
        for data in bad_cases:
            with self.subTest(data=data):
                with self.assertRaises(ModelError):
                    parse_chat_completion(data, [])

    def test_tool_call_rejects_non_dict_arguments(self):
        with self.assertRaises(ValueError):
            ToolCall("c", "read", ["bad"])


if __name__ == "__main__":
    unittest.main()
