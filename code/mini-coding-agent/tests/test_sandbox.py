"""沙箱路径约束、命令白名单、超时与输出上限的离线测试。"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mini_coding_agent.sandbox import Sandbox, SandboxViolation


class SandboxPathTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.root = self.base / "workspace"
        self.outside = self.base / "outside"
        self.root.mkdir()
        self.outside.mkdir()
        (self.root / "a.txt").write_text("hello\n", encoding="utf-8")
        (self.root / "sub").mkdir()
        (self.root / "sub" / "b.py").write_text("print('b')\n", encoding="utf-8")
        (self.outside / "secret.txt").write_text("secret", encoding="utf-8")
        self.sandbox = Sandbox(self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def test_resolve_valid_relative_paths(self):
        self.assertEqual(self.sandbox.resolve("a.txt"), (self.root / "a.txt").resolve())
        self.assertEqual(
            self.sandbox.resolve("sub/b.py"), (self.root / "sub" / "b.py").resolve()
        )
        self.assertEqual(self.sandbox.resolve("."), self.root.resolve())

    def test_resolve_rejects_escape_and_absolute(self):
        cases = ["", "../outside/secret.txt", "sub/../../outside/secret.txt", "/etc/passwd"]
        for raw in cases:
            with self.subTest(path=raw):
                with self.assertRaises(SandboxViolation):
                    self.sandbox.resolve(raw)

    def test_resolve_rejects_symlink_escape(self):
        link = self.root / "link.txt"
        try:
            link.symlink_to(self.outside / "secret.txt")
        except OSError:
            self.skipTest("当前文件系统不支持符号链接")
        with self.assertRaises(SandboxViolation):
            self.sandbox.resolve("link.txt")
        with self.assertRaises(SandboxViolation):
            self.sandbox.read_text("link.txt")

    def test_write_rejects_escape_via_symlink_dir(self):
        link_dir = self.root / "escape_dir"
        try:
            link_dir.symlink_to(self.outside, target_is_directory=True)
        except OSError:
            self.skipTest("当前文件系统不支持符号链接")
        with self.assertRaises(SandboxViolation):
            self.sandbox.write_text("escape_dir/new.txt", "x")
        self.assertFalse((self.outside / "new.txt").exists())

    def test_read_write_and_limits(self):
        self.assertEqual(self.sandbox.read_text("a.txt"), "hello\n")
        new_path = self.sandbox.write_text("new/dir/c.txt", "内容")
        self.assertTrue(new_path.exists())
        self.assertEqual(self.sandbox.read_text("new/dir/c.txt"), "内容")

        small = Sandbox(self.root, max_file_bytes=4)
        with self.assertRaises(SandboxViolation):
            small.read_text("a.txt")
        with self.assertRaises(SandboxViolation):
            small.write_text("big.txt", "12345")

        readonly = Sandbox(self.root, mode="readonly")
        self.assertEqual(readonly.read_text("a.txt"), "hello\n")
        with self.assertRaises(SandboxViolation):
            readonly.write_text("nope.txt", "x")

    def test_write_rejects_directory_and_root(self):
        with self.assertRaises(SandboxViolation):
            self.sandbox.write_text(".", "x")
        with self.assertRaises(SandboxViolation):
            self.sandbox.write_text("sub", "x")

    def test_iter_files_skips_internal_dirs_and_outside_symlinks(self):
        (self.root / ".git").mkdir()
        (self.root / ".git" / "config").write_text("[core]\n", encoding="utf-8")
        (self.root / "__pycache__").mkdir()
        (self.root / "__pycache__" / "x.pyc").write_text("x", encoding="utf-8")
        try:
            (self.root / "link_out.txt").symlink_to(self.outside / "secret.txt")
        except OSError:
            pass
        files = self.sandbox.iter_files()
        self.assertEqual(files, ["a.txt", "sub/b.py"])
        self.assertEqual(self.sandbox.iter_files("sub"), ["sub/b.py"])


class SandboxCommandTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "workspace"
        self.outside = Path(self._tmp.name) / "outside"
        self.root.mkdir()
        self.outside.mkdir()
        (self.root / "hello.txt").write_text("hello sandbox", encoding="utf-8")
        (self.root / "script.py").write_text(
            "import os, pathlib, sys\n"
            "print('script-ok', sys.argv[1:])\n"
            "print('has-key', 'MINI_AGENT_API_KEY' in os.environ)\n"
            "print('cwd-name', pathlib.Path.cwd().name)\n",
            encoding="utf-8",
        )
        (self.root / "fail.py").write_text(
            "import sys\nprint('bad', file=sys.stderr)\nsys.exit(3)\n",
            encoding="utf-8",
        )
        (self.root / "slow.py").write_text(
            "import time\ntime.sleep(5)\nprint('too late')\n", encoding="utf-8"
        )
        self.sandbox = Sandbox(self.root, timeout=2.0)

    def tearDown(self):
        self._tmp.cleanup()

    def test_echo_and_whitelisted_commands(self):
        result = self.sandbox.run_command("echo hello world")
        self.assertTrue(result.ok)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "hello world")

        cat = self.sandbox.run_command("cat hello.txt")
        self.assertTrue(cat.ok)
        self.assertIn("hello sandbox", cat.stdout)

        listed = self.sandbox.run_command("ls")
        self.assertTrue(listed.ok)
        self.assertIn("hello.txt", listed.stdout)

    def test_python_script_runs_in_workspace_without_secrets(self):
        with mock.patch.dict(
            os.environ, {"MINI_AGENT_API_KEY": "should-not-leak", "OTHER_TOKEN": "x"}
        ):
            result = self.sandbox.run_command("python3 script.py alpha beta")
        self.assertTrue(result.ok)
        self.assertIn("script-ok ['alpha', 'beta']", result.stdout)
        self.assertIn("has-key False", result.stdout)
        self.assertEqual(result.stdout.strip().splitlines()[-1], "cwd-name workspace")

    def test_nonzero_exit_is_returned_not_raised(self):
        result = self.sandbox.run_command("python3 fail.py")
        self.assertFalse(result.ok)
        self.assertEqual(result.returncode, 3)
        self.assertIn("bad", result.stderr)

    def test_rejects_non_whitelisted_and_shell_features(self):
        commands = [
            "rm -rf .",
            "curl http://example.com",
            "echo ok; echo second",
            "echo hi | cat",
            "cat hello.txt > copy.txt",
            "python3 -c 'print(1)'",
            "python3 /etc/passwd.py",
            "cat ../outside/secret.txt",
        ]
        for command in commands:
            with self.subTest(command=command):
                with self.assertRaises(SandboxViolation):
                    self.sandbox.run_command(command)

    def test_rejects_bad_cwd_and_script_without_arguments(self):
        with self.assertRaises(SandboxViolation):
            self.sandbox.run_command("echo hi", cwd="..")
        with self.assertRaises(SandboxViolation):
            self.sandbox.run_command("python3")
        with self.assertRaises(SandboxViolation):
            self.sandbox.run_command("python3 -m http.server")
        with self.assertRaises(SandboxViolation):
            self.sandbox.run_command("python3 script.py ../../outside/secret.txt")

    def test_timeout_terminates_command(self):
        result = self.sandbox.run_command("python3 slow.py", timeout=0.1)
        self.assertTrue(result.timed_out)
        self.assertFalse(result.ok)
        self.assertIsNone(result.returncode)
        self.assertIn("超时", result.stderr)
        self.assertNotIn("too late", result.stdout)

    def test_output_clipping(self):
        short = Sandbox(self.root, max_output_chars=30)
        result = short.run_command("echo " + "A" * 120)
        self.assertTrue(result.truncated)
        self.assertIn("截断", result.stdout)
        self.assertLess(len(result.stdout), 120)


if __name__ == "__main__":
    unittest.main()
