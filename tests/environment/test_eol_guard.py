"""Tests for the line-ending guard hook: python -m unittest discover -s tests"""
import json
import os
import subprocess
import sys
import tempfile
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

    def test_resolves_a_relative_path_against_the_session_folder(self):
        doc = self.write("docs/guide.md", b"a\r\n")
        self.run_hook("Write", {"file_path": "docs/guide.md"})
        self.assertEqual(doc.read_bytes(), b"a\n")

    def test_leaves_files_a_shell_command_wrote_alone(self):
        notes = self.write("notes.md", b"a\r\nb\r\n")
        self.assertEqual(self.run_hook("Bash", {"command": "python write.py"}), "")
        self.assertEqual(notes.read_bytes(), b"a\r\nb\r\n")

    def test_leaves_correct_and_binary_files_alone_and_stays_silent(self):
        good = self.write("good.md", b"a\nb\n")
        image = self.write("logo.png", b"\x89PNG\r\n\x1a\n\0\r\n")
        self.assertEqual(self.run_hook("Write", {"file_path": str(good)}), "")
        self.assertEqual(self.run_hook("Write", {"file_path": str(image)}), "")
        self.assertEqual((good.read_bytes(), image.read_bytes()), (b"a\nb\n", b"\x89PNG\r\n\x1a\n\0\r\n"))

    def test_leaves_files_without_an_eol_attribute_alone(self):
        kept = self.write("vendor.keep", b"a\r\nb\n")
        self.run_hook("Write", {"file_path": str(kept)})
        self.assertEqual(kept.read_bytes(), b"a\r\nb\n")

    def test_leaves_a_file_outside_the_repository_alone_when_the_session_is_inside(self):
        with tempfile.TemporaryDirectory() as outside:
            path = Path(outside) / "note.md"
            path.write_bytes(b"a\r\n")
            self.run_hook("Write", {"file_path": str(path)})
            self.assertEqual(path.read_bytes(), b"a\r\n")

    def test_leaves_a_file_reached_through_a_link_out_of_the_repository_alone(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "note.md"
            target.write_bytes(b"a\r\n")
            try:
                os.symlink(target, self.root / "note.md")
            except OSError:
                self.skipTest("symbolic links are not permitted here")
            self.run_hook("Write", {"file_path": str(self.root / "note.md")})
            self.assertEqual(target.read_bytes(), b"a\r\n")

    def test_leaves_a_file_git_treats_as_binary_alone(self):
        log = self.write("progress.log", b"step 1\rstep 2\r\ndone\r\n")
        self.run_hook("Write", {"file_path": str(log)})
        self.assertEqual(log.read_bytes(), b"step 1\rstep 2\r\ndone\r\n")

    def test_leaves_a_file_stored_with_crlf_alone(self):
        self.write(".gitattributes", b"")
        legacy = self.write("legacy.md", b"a\r\nb\r\n")
        subprocess.run(["git", "-C", str(self.root), "-c", "core.autocrlf=false", "add", "legacy.md"], check=True)
        self.write(".gitattributes", b"* text=auto eol=lf\n")
        legacy.write_bytes(b"a\r\nb\r\nc\r\n")
        self.run_hook("Write", {"file_path": str(legacy)})
        self.assertEqual(legacy.read_bytes(), b"a\r\nb\r\nc\r\n")

    def test_leaves_an_ignored_file_alone(self):
        self.write(".gitignore", b"local.md\n")
        local = self.write("local.md", b"a\r\n")
        self.run_hook("Write", {"file_path": str(local)})
        self.assertEqual(local.read_bytes(), b"a\r\n")

    def test_does_nothing_outside_a_repository(self):
        with tempfile.TemporaryDirectory() as outside:
            path = Path(outside) / "note.md"
            path.write_bytes(b"a\r\n")
            self.assertEqual(self.run_hook("Write", {"file_path": str(path)}, cwd=outside), "")
            self.assertEqual(path.read_bytes(), b"a\r\n")


if __name__ == "__main__":
    unittest.main()
