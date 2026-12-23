"""六个工具的契约与边界测试（离线、临时工作区）。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mini_coding_agent.sandbox import Sandbox, SandboxViolation
from mini_coding_agent.tools import ToolError, default_registry
from mini_coding_agent.tools import bash as bash_tool
from mini_coding_agent.tools import edit as edit_tool
from mini_coding_agent.tools import find as find_tool
from mini_coding_agent.tools import grep as grep_tool
from mini_coding_agent.tools import read as read_tool
from mini_coding_agent.tools import write as write_tool


class ToolsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "workspace"
        self.root.mkdir()
        (self.root / "main.py").write_text(
            "def add(a, b):\n    return a + b\n\n# TODO fix ME\n", encoding="utf-8"
        )
        (self.root / "notes.txt").write_text("hello Add world\n", encoding="utf-8")
        (self.root / "sub").mkdir()
        (self.root / "sub" / "util.py").write_text(
            "def mul(a, b):\n    return a * b\n", encoding="utf-8"
        )
        (self.root / "sub" / "deep").mkdir()
        (self.root / "sub" / "deep" / "x.py").write_text("VALUE = 1\n", encoding="utf-8")
        (self.root / ".git").mkdir()
        (self.root / ".git" / "config").write_text("[core]\n", encoding="utf-8")
        (self.root / "__pycache__").mkdir()
        (self.root / "__pycache__" / "main.pyc").write_text("x", encoding="utf-8")
        self.sandbox = Sandbox(self.root)
        self.registry = default_registry()

    def tearDown(self):
        self._tmp.cleanup()

    # ---- 注册表 -------------------------------------------------------

    def test_registry_lists_six_tools_and_unknown_errors(self):
        self.assertEqual(
            self.registry.names(), ["read", "write", "edit", "bash", "grep", "find"]
        )
        tools = self.registry.list_tools()
        self.assertEqual(len(tools), 6)
        for item in tools:
            self.assertEqual(set(item), {"name", "description", "parameters"})
            self.assertEqual(item["parameters"]["type"], "object")
        with self.assertRaises(ToolError):
            self.registry.execute("no_such_tool", {}, self.sandbox)
        with self.assertRaises(ToolError):
            self.registry.execute("read", ["not", "a", "dict"], self.sandbox)

    # ---- read ---------------------------------------------------------

    def test_read_full_and_line_range(self):
        full = read_tool.run({"path": "main.py"}, self.sandbox)
        self.assertTrue(full["ok"])
        self.assertIn("def add", full["content"])
        self.assertEqual(full["total_lines"], 4)

        part = read_tool.run({"path": "main.py", "start_line": 2, "end_line": 3}, self.sandbox)
        self.assertEqual(part["content"], "    return a + b\n")
        self.assertEqual(part["start_line"], 2)
        self.assertEqual(part["end_line"], 3)

        with self.assertRaises(ToolError):
            read_tool.run({"path": "main.py", "start_line": 0}, self.sandbox)
        with self.assertRaises(ToolError):
            read_tool.run({"path": "main.py", "start_line": 3, "end_line": 2}, self.sandbox)
        with self.assertRaises(ToolError):
            read_tool.run({}, self.sandbox)
        with self.assertRaises(SandboxViolation):
            read_tool.run({"path": "missing.txt"}, self.sandbox)

    # ---- write --------------------------------------------------------

    def test_write_creates_and_overwrites(self):
        result = write_tool.run({"path": "new/out.txt", "content": "你好"}, self.sandbox)
        self.assertTrue(result["created"])
        self.assertEqual(result["path"], "new/out.txt")
        self.assertEqual(result["written_chars"], 2)
        self.assertEqual((self.root / "new" / "out.txt").read_text(encoding="utf-8"), "你好")

        again = write_tool.run({"path": "new/out.txt", "content": "覆盖"}, self.sandbox)
        self.assertFalse(again["created"])
        self.assertEqual((self.root / "new" / "out.txt").read_text(encoding="utf-8"), "覆盖")
        with self.assertRaises(ToolError):
            write_tool.run({"path": "x.txt"}, self.sandbox)
        with self.assertRaises(SandboxViolation):
            write_tool.run({"path": "../escape.txt", "content": "x"}, self.sandbox)

    # ---- edit ---------------------------------------------------------

    def test_edit_exact_replace_and_errors(self):
        result = edit_tool.run(
            {
                "path": "main.py",
                "old_text": "return a + b",
                "new_text": "return a + b + 0",
            },
            self.sandbox,
        )
        self.assertEqual(result["replacements"], 1)
        self.assertIn("return a + b + 0", (self.root / "main.py").read_text(encoding="utf-8"))

        with self.assertRaises(ToolError):
            edit_tool.run(
                {"path": "main.py", "old_text": "not there", "new_text": "x"},
                self.sandbox,
            )
        with self.assertRaises(ToolError):
            edit_tool.run(
                {"path": "main.py", "old_text": "a", "new_text": "a"},
                self.sandbox,
            )
        with self.assertRaises(ToolError):
            edit_tool.run({"path": "main.py", "old_text": "", "new_text": "x"}, self.sandbox)

    def test_edit_requires_unique_match_or_replace_all(self):
        (self.root / "dup.txt").write_text("x = 1\nx = 1\n", encoding="utf-8")
        with self.assertRaises(ToolError) as ctx:
            edit_tool.run(
                {"path": "dup.txt", "old_text": "x = 1", "new_text": "x = 2"},
                self.sandbox,
            )
        self.assertIn("2 次", str(ctx.exception))
        result = edit_tool.run(
            {
                "path": "dup.txt",
                "old_text": "x = 1",
                "new_text": "x = 2",
                "replace_all": True,
            },
            self.sandbox,
        )
        self.assertEqual(result["replacements"], 2)
        self.assertEqual(
            (self.root / "dup.txt").read_text(encoding="utf-8"), "x = 2\nx = 2\n"
        )

    # ---- grep ---------------------------------------------------------

    def test_grep_regex_literal_include_and_limit(self):
        regex_hits = grep_tool.run({"pattern": r"def \w+", "include": "*.py"}, self.sandbox)
        paths = [(m["path"], m["line"]) for m in regex_hits["matches"]]
        self.assertEqual(paths, [("main.py", 1), ("sub/util.py", 1)])

        literal_hits = grep_tool.run(
            {"pattern": "a + b", "regex": False, "path": "main.py"}, self.sandbox
        )
        self.assertEqual(literal_hits["count"], 1)

        case_hits = grep_tool.run(
            {"pattern": "add", "ignore_case": True, "include": "*.txt"}, self.sandbox
        )
        self.assertEqual(case_hits["count"], 1)
        self.assertEqual(case_hits["matches"][0]["path"], "notes.txt")

        limited = grep_tool.run(
            {"pattern": "a", "regex": False, "max_matches": 1}, self.sandbox
        )
        self.assertEqual(limited["count"], 1)
        self.assertTrue(limited["truncated"])

        self.assertNotIn(
            ".git/config",
            [m["path"] for m in grep_tool.run({"pattern": "core"}, self.sandbox)["matches"]],
        )
        with self.assertRaises(ToolError):
            grep_tool.run({"pattern": "("}, self.sandbox)
        with self.assertRaises(ToolError):
            grep_tool.run({"pattern": ""}, self.sandbox)

    # ---- find ---------------------------------------------------------

    def test_find_glob_path_depth_and_limit(self):
        found = find_tool.run({"pattern": "*.py"}, self.sandbox)
        self.assertEqual(found["files"], ["main.py", "sub/deep/x.py", "sub/util.py"])
        self.assertEqual(found["count"], 3)

        double_star = find_tool.run({"pattern": "**/*.py"}, self.sandbox)
        self.assertEqual(double_star["files"], found["files"])

        scoped = find_tool.run({"pattern": "*.py", "path": "sub"}, self.sandbox)
        self.assertEqual(scoped["files"], ["sub/deep/x.py", "sub/util.py"])

        shallow = find_tool.run({"pattern": "*", "max_depth": 0}, self.sandbox)
        self.assertEqual(shallow["files"], ["main.py", "notes.txt"])

        limited = find_tool.run({"pattern": "*.py", "max_results": 1}, self.sandbox)
        self.assertEqual(limited["count"], 1)
        self.assertTrue(limited["truncated"])
        with self.assertRaises(ToolError):
            find_tool.run({"pattern": "*", "max_depth": -1}, self.sandbox)

    # ---- bash ---------------------------------------------------------

    def test_bash_tool_results(self):
        ok = bash_tool.run({"command": "echo hello"}, self.sandbox)
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["stdout"].strip(), "hello")

        fail = bash_tool.run({"command": "python3 -m unittest no_such_module"}, self.sandbox)
        self.assertFalse(fail["ok"])
        self.assertNotEqual(fail["returncode"], 0)

        with self.assertRaises(SandboxViolation):
            bash_tool.run({"command": "rm -rf ."}, self.sandbox)
        with self.assertRaises(ToolError):
            bash_tool.run({"command": ""}, self.sandbox)
        with self.assertRaises(ToolError):
            bash_tool.run({"command": "echo hi", "timeout": "abc"}, self.sandbox)


if __name__ == "__main__":
    unittest.main()
