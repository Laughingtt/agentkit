"""权限规则、三档优先级与审批回调的离线测试。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mini_coding_agent.permissions import (
    ALLOW,
    ASK,
    DENY,
    ApprovalRequest,
    PermissionPolicy,
    Rule,
    auto_approve,
    auto_deny,
    interactive_approver,
    normalize_target,
)


class PermissionRulesTest(unittest.TestCase):
    def test_default_policy_verdicts(self):
        policy = PermissionPolicy()
        self.assertEqual(policy.decide("read", {"path": "src/app.py"}).verdict, ALLOW)
        self.assertEqual(policy.decide("grep", {"pattern": "x"}).verdict, ALLOW)
        self.assertEqual(policy.decide("find", {"pattern": "*.py"}).verdict, ALLOW)
        self.assertEqual(policy.decide("write", {"path": "src/app.py"}).verdict, ASK)
        self.assertEqual(policy.decide("edit", {"path": "src/app.py"}).verdict, ASK)
        self.assertEqual(policy.decide("bash", {"command": "python3 test.py"}).verdict, ASK)

    def test_default_denies_dangerous_targets_and_commands(self):
        policy = PermissionPolicy()
        self.assertEqual(policy.decide("write", {"path": ".git/config"}).verdict, DENY)
        self.assertEqual(policy.decide("read", {"path": ".git/config"}).verdict, DENY)
        self.assertEqual(policy.decide("write", {"path": "sub/.git/config"}).verdict, DENY)
        self.assertEqual(policy.decide("read", {"path": ".env"}).verdict, DENY)
        self.assertEqual(policy.decide("read", {"path": "sub/.env"}).verdict, DENY)
        for command in ["rm -rf build", "sudo ls", "curl http://x", "wget http://x", "sh x"]:
            with self.subTest(command=command):
                self.assertEqual(policy.decide("bash", {"command": command}).verdict, DENY)
        # .gitignore 不是 .git 目录，不能被误判。
        self.assertEqual(policy.decide("read", {"path": "src/.gitignore"}).verdict, ALLOW)
        self.assertEqual(policy.decide("write", {"path": "src/.gitignore"}).verdict, ASK)

    def test_specific_allow_can_override_generic_ask_and_deny_wins(self):
        rules = [
            Rule("write", "*", ASK, "默认询问"),
            Rule("write", "notes/*", ALLOW, "笔记目录自动放行"),
            Rule("write", "notes/secret.txt", DENY, "这个文件禁止写"),
        ]
        policy = PermissionPolicy(rules)
        self.assertEqual(policy.decide("write", {"path": "notes/a.txt"}).verdict, ALLOW)
        self.assertEqual(policy.decide("write", {"path": "src/a.txt"}).verdict, ASK)
        self.assertEqual(policy.decide("write", {"path": "notes/secret.txt"}).verdict, DENY)
        # 规则书写顺序不影响结果。
        reversed_policy = PermissionPolicy(list(reversed(rules)))
        self.assertEqual(reversed_policy.decide("write", {"path": "notes/a.txt"}).verdict, ALLOW)
        self.assertEqual(
            reversed_policy.decide("write", {"path": "notes/secret.txt"}).verdict, DENY
        )

    def test_tie_between_allow_and_ask_prefers_ask(self):
        rules = [Rule("write", "a/*", ALLOW), Rule("write", "a/*", ASK)]
        policy = PermissionPolicy(rules)
        self.assertEqual(policy.decide("write", {"path": "a/file.txt"}).verdict, ASK)

    def test_default_verdict_when_no_rule_matches(self):
        policy = PermissionPolicy([], default=DENY)
        decision = policy.decide("read", {"path": "a.txt"})
        self.assertEqual(decision.verdict, DENY)
        self.assertIn("默认", decision.reason)
        self.assertIsNone(decision.matched_rule)

    def test_normalize_target(self):
        self.assertEqual(normalize_target("write", {"path": "./src/a.py"}), "src/a.py")
        self.assertEqual(normalize_target("find", {}), ".")
        self.assertEqual(normalize_target("bash", {"command": "echo hi"}), "echo hi")


class ApprovalTest(unittest.TestCase):
    def test_allow_and_deny_do_not_call_approver(self):
        calls = []

        def approver(request):
            calls.append(request)
            return True

        policy = PermissionPolicy()
        allowed = policy.authorize("read", {"path": "a.txt"}, approver)
        self.assertTrue(allowed.allowed)
        self.assertFalse(allowed.asked)
        denied = policy.authorize("write", {"path": ".git/config"}, approver)
        self.assertFalse(denied.allowed)
        self.assertFalse(denied.asked)
        self.assertEqual(calls, [])

    def test_ask_calls_approver_and_records_result(self):
        seen: list[ApprovalRequest] = []

        def approver(request):
            seen.append(request)
            return "yes"

        policy = PermissionPolicy()
        result = policy.authorize("write", {"path": "a.txt"}, approver)
        self.assertTrue(result.allowed)
        self.assertTrue(result.asked)
        self.assertTrue(result.approved)
        self.assertEqual(result.verdict, ASK)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].tool, "write")
        self.assertEqual(seen[0].target, "a.txt")

        self.assertFalse(policy.authorize("write", {"path": "a.txt"}, auto_deny).allowed)
        self.assertTrue(policy.authorize("write", {"path": "a.txt"}, auto_approve).allowed)

    def test_ask_without_approver_or_with_exception_is_denied(self):
        policy = PermissionPolicy()
        no_callback = policy.authorize("write", {"path": "a.txt"})
        self.assertFalse(no_callback.allowed)
        self.assertTrue(no_callback.asked)
        self.assertFalse(no_callback.approved)

        def broken(request):
            raise RuntimeError("审批界面崩了")

        failed = policy.authorize("write", {"path": "a.txt"}, broken)
        self.assertFalse(failed.allowed)
        self.assertIn("审批回调出错", failed.reason)

    def test_interactive_approver_uses_injected_input(self):
        messages: list[str] = []
        approver = interactive_approver(
            input_fn=lambda prompt: "y",
            output_fn=messages.append,
        )
        request = ApprovalRequest("edit", {"path": "a.py"}, "a.py", "需要确认")
        self.assertTrue(approver(request))
        self.assertTrue(any("需要审批" in line for line in messages))

        deny_approver = interactive_approver(
            input_fn=lambda prompt: "n", output_fn=lambda text: None
        )
        self.assertFalse(deny_approver(request))


if __name__ == "__main__":
    unittest.main()
