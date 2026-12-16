"""Tests for the line-ending guard hook: python -m unittest discover -s tests"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[2] / "environment" / "hooks" / "eol_guard.py"


class EolGuardTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.write(".gitattributes", b"* text=auto eol=lf\n*.bat text eol=crlf\n*.png binary\n*.keep !eol\n")

    def tearDown(self):
        self.folder.cleanup()

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def run_hook(self, tool, tool_input=None, cwd=None):
        event = {"tool_name": tool, "tool_input": tool_input or {}, "cwd": str(cwd or self.root)}
        result = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_restores_lf_in_the_file_an_edit_tool_wrote_and_tells_the_agent(self):
        doc = self.write("docs/guide.md", b"one\r\ntwo\nthree\r\n")
        output = self.run_hook("Edit", {"file_path": str(doc)})
        self.assertEqual(doc.read_bytes(), b"one\ntwo\nthree\n")
        self.assertIn("docs/guide.md", json.loads(output)["hookSpecificOutput"]["additionalContext"])

    def test_restores_crlf_where_the_attributes_ask_for_it(self):
        script = self.write("run.bat", b"echo one\necho two\r\n")
        self.run_hook("Write", {"file_path": str(script)})
        self.assertEqual(script.read_bytes(), b"echo one\r\necho two\r\n")

    def test_after_a_shell_command_fixes_recently_changed_files_only(self):
        fresh = self.write("notes.md", b"a\r\nb\r\n")
        old = self.write("old.md", b"a\r\nb\r\n")
        long_ago = time.time() - 3600
        os.utime(old, (long_ago, long_ago))
        self.run_hook("Bash", {"command": "python write.py"})
        self.assertEqual(fresh.read_bytes(), b"a\nb\n")
        self.assertEqual(old.read_bytes(), b"a\r\nb\r\n")

    def test_leaves_correct_and_binary_files_alone_and_stays_silent(self):
        good = self.write("good.md", b"a\nb\n")
        image = self.write("logo.png", b"\x89PNG\r\n\x1a\n\0\r\n")
        self.assertEqual(self.run_hook("Bash", {"command": "ls"}), "")
        self.assertEqual((good.read_bytes(), image.read_bytes()), (b"a\nb\n", b"\x89PNG\r\n\x1a\n\0\r\n"))

    def test_leaves_files_without_an_eol_attribute_alone(self):
        kept = self.write("vendor.keep", b"a\r\nb\n")
        self.run_hook("Write", {"file_path": str(kept)})
        self.assertEqual(kept.read_bytes(), b"a\r\nb\n")

    def test_does_nothing_outside_a_repository(self):
        with tempfile.TemporaryDirectory() as outside:
            path = Path(outside) / "note.md"
            path.write_bytes(b"a\r\n")
            self.assertEqual(self.run_hook("Write", {"file_path": str(path)}, cwd=outside), "")
            self.assertEqual(path.read_bytes(), b"a\r\n")


if __name__ == "__main__":
    unittest.main()
