"""JSONL 会话树：保存、恢复、分叉、切换与损坏检测。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mini_coding_agent.session import Session


class SessionTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "session.jsonl"

    def tearDown(self):
        self._tmp.cleanup()

    def test_append_jsonl_and_reload(self):
        session = Session(self.path)
        root = session.append("meta", {"task": "demo"}, parent_id=None)
        msg1 = session.append_message("user", "修 bug")
        msg2 = session.append("message", {"role": "assistant", "content": "好的"})

        lines = self.path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 3)
        first = json.loads(lines[0])
        self.assertEqual(first["id"], root)
        self.assertIsNone(first["parentId"])
        second = json.loads(lines[1])
        self.assertEqual(second["parentId"], root)
        self.assertEqual(second["type"], "message")
        self.assertEqual(second["data"]["content"], "修 bug")
        third = json.loads(lines[2])
        self.assertEqual(third["parentId"], msg1)
        self.assertEqual(third["id"], msg2)

        restored = Session.load(self.path)
        self.assertEqual(len(restored.nodes), 3)
        self.assertEqual(restored.current_id, msg2)
        self.assertEqual(
            restored.messages(),
            [
                {"role": "user", "content": "修 bug"},
                {"role": "assistant", "content": "好的"},
            ],
        )
        # 恢复到中间节点
        restored_mid = Session.load(self.path, entry_id=msg1)
        self.assertEqual(restored_mid.messages(), [{"role": "user", "content": "修 bug"}])

    def test_save_unbound_session_and_append_only_prefix(self):
        session = Session()
        root = session.append("meta", {}, parent_id=None)
        user = session.append_message("user", "你好")
        session.save(self.path)
        self.assertEqual(len(self.path.read_text(encoding="utf-8").splitlines()), 2)

        before = self.path.read_text(encoding="utf-8")
        session.append_message("assistant", "世界")
        after = self.path.read_text(encoding="utf-8")
        self.assertTrue(after.startswith(before))
        self.assertEqual(len(after.splitlines()), 3)
        self.assertTrue(session.path == self.path)
        self.assertEqual(session.path_to()[-1]["parentId"], user)
        self.assertEqual(session.path_to()[0]["id"], root)

    def test_fork_and_switch_branches_are_isolated(self):
        session = Session()
        root = session.append("meta", {}, parent_id=None)
        start = session.append_message("user", "起点")
        branch_a = session.fork("尝试A")
        a_msg = session.append_message("assistant", "A 回答")

        # 回到起点另开 B 分支
        session.switch_to(start)
        branch_b = session.fork("尝试B")
        b_msg = session.append_message("assistant", "B 回答")

        self.assertEqual(
            session.messages(),
            [{"role": "user", "content": "起点"}, {"role": "assistant", "content": "B 回答"}],
        )
        self.assertEqual(session.branches(), {"尝试A": branch_a, "尝试B": branch_b})

        leaf_a = session.switch_branch("尝试A")
        self.assertEqual(leaf_a, a_msg)
        self.assertEqual(
            session.messages(),
            [{"role": "user", "content": "起点"}, {"role": "assistant", "content": "A 回答"}],
        )
        # 在 A 分支续写
        a_next = session.append_message("user", "A 继续")
        self.assertEqual(session.current_id, a_next)

        leaf_b = session.switch_branch("尝试B")
        self.assertEqual(leaf_b, b_msg)
        self.assertEqual(session.messages()[-1]["content"], "B 回答")
        self.assertNotIn("A 继续", [m["content"] for m in session.messages()])
        self.assertEqual(session.current_id, b_msg)

        # 根节点与分叉节点都在，树形文本能看到分支名
        tree = session.render_tree()
        self.assertIn("尝试A", tree)
        self.assertIn("尝试B", tree)
        self.assertIn(root, tree)

    def test_resume_and_errors(self):
        session = Session()
        first = session.append_message("user", "第一句")
        session.append_message("assistant", "第二句")
        self.assertEqual(len(session.resume(first)), 1)
        with self.assertRaises(KeyError):
            session.switch_to("missing")
        with self.assertRaises(KeyError):
            session.append_message("user", "x", parent_id="missing")
        with self.assertRaises(ValueError):
            session.append("message", {"role": "user"}, entry_id=first)
        with self.assertRaises(KeyError):
            session.switch_branch("不存在")

    def test_corrupted_files_raise_clear_errors(self):
        self.path.write_text("{not json}\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            Session(self.path)

        self.path.write_text('{"id":"n1","parentId":"missing","type":"message","data":{}}\n', encoding="utf-8")
        with self.assertRaises(ValueError):
            Session(self.path)

        self.path.write_text(
            '{"id":"n1","parentId":null,"type":"message","data":{"role":"user","content":"a"}}\n'
            '{"id":"n1","parentId":null,"type":"message","data":{"role":"user","content":"b"}}\n',
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            Session(self.path)

        missing = Path(self._tmp.name) / "no.jsonl"
        with self.assertRaises(FileNotFoundError):
            Session.load(missing)


if __name__ == "__main__":
    unittest.main()
