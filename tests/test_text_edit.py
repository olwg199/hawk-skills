"""Tests for tools/text-edit.py: python -m unittest discover -s tests"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "text-edit.py"


class ReplaceTests(unittest.TestCase):
    SETUP = "# Setup\n\nRun the installer with `--all`; it needs Git.\n\nThen restart the agent.\n"

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def write(self, name, text):
        path = self.root / name
        path.write_bytes(text.encode("utf-8"))
        return path

    def run_tool(self, *args):
        return subprocess.run([sys.executable, str(TOOL), *args], cwd=self.root, capture_output=True, text=True,
                              encoding="utf-8")

    def edit(self, *args):
        result = self.run_tool(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_puts_the_new_text_exactly_in_place_of_the_old(self):
        doc = self.write("setup.md", self.SETUP)
        self.edit("replace", "setup.md", "--old", "Run the installer with `--all`; it needs Git.",
                      "--new", "Run `install.py`.", "--apply")
        self.assertEqual(doc.read_text(encoding="utf-8"), "# Setup\n\nRun `install.py`.\n\nThen restart the agent.\n")

    def test_previews_without_apply(self):
        doc = self.write("setup.md", self.SETUP)
        output = self.edit("replace", "setup.md", "--old", "it needs Git", "--new", "it needs Python")
        self.assertIn("setup.md:3:", output)
        self.assertEqual(doc.read_text(encoding="utf-8"), self.SETUP)

    def test_refuses_missing_or_repeated_old_text_and_changes_nothing(self):
        doc = self.write("setup.md", self.SETUP)
        for old in ("needs Rust", "t"):
            result = self.run_tool("replace", "setup.md", "--old", old, "--new", "x", "--apply")
            self.assertEqual(result.returncode, 2)
            self.assertIn("exactly once", result.stderr)
        self.assertEqual(doc.read_text(encoding="utf-8"), self.SETUP)

    def test_refuses_old_text_that_matches_at_two_overlapping_places(self):
        doc = self.write("rows.md", "aaa\n")
        result = self.run_tool("replace", "rows.md", "--old", "aa", "--new", "b", "--apply")
        self.assertEqual(result.returncode, 2)
        self.assertIn("more than once", result.stderr)
        self.assertEqual(doc.read_bytes(), b"aaa\n")

    def test_replaces_text_across_lines_from_files_and_keeps_crlf(self):
        doc = self.root / "setup.md"
        doc.write_bytes(self.SETUP.replace("\n", "\r\n").encode("utf-8"))
        self.write("old.txt", "it needs Git.\n\nThen restart\n")
        self.write("new.txt", "it needs Python.\n\nThen reopen\n")
        self.edit("replace", "setup.md", "--old-file", "old.txt", "--new-file", "new.txt", "--apply")
        self.assertEqual(doc.read_bytes(),
                         b"# Setup\r\n\r\nRun the installer with `--all`; it needs Python.\r\n\r\nThen reopen the agent.\r\n")

    def test_keeps_a_byte_order_mark(self):
        doc = self.root / "setup.md"
        doc.write_bytes(b"\xef\xbb\xbf" + self.SETUP.encode("utf-8"))
        self.edit("replace", "setup.md", "--old", "it needs Git", "--new", "it needs Python", "--apply")
        self.assertTrue(doc.read_bytes().startswith(b"\xef\xbb\xbf# Setup"))

    def test_refuses_a_file_with_mixed_line_endings_and_changes_nothing(self):
        doc = self.root / "setup.md"
        mixed = b"# Setup\r\n\nRun it; it needs Git.\n"
        doc.write_bytes(mixed)
        result = self.run_tool("replace", "setup.md", "--old", "it needs Git", "--new", "x", "--apply")
        self.assertEqual(result.returncode, 2)
        self.assertIn("mixes CRLF and LF", result.stderr)
        self.assertEqual(doc.read_bytes(), mixed)

    def test_needs_exactly_one_source_for_each_text(self):
        self.write("setup.md", self.SETUP)
        self.write("old.txt", "Git")
        result = self.run_tool("replace", "setup.md", "--old", "Git", "--old-file", "old.txt", "--new", "x")
        self.assertEqual(result.returncode, 2)
        self.assertIn("exactly one of --old and --old-file", result.stderr)


if __name__ == "__main__":
    unittest.main()
