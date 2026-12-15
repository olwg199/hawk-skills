def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only.
- `docs/usage.md` documents every command-line flag of `cleanup.py`; change it together with the flags.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("tests/__init__.py", "")
    repo.write("cleanup.py", r"""import argparse
from pathlib import Path


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Delete build folders older than a number of days.")
    parser.add_argument("root", type=Path)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--dry-run", action="store_true", help="list folders without deleting them")
    return parser.parse_args(argv)
""")
    repo.write("docs/usage.md", r"""# Using cleanup.py

`python cleanup.py <root> [--days N] [--dry-run]`

- `--days N`: delete build folders older than N days (default 30).
- `--dry-run`: list the folders that would be deleted and delete nothing. Run it first on shared machines.
""")
    repo.write("README.md", r"""# build-cleanup

Deletes old build folders. Start with `python cleanup.py ~/builds --dry-run`; all flags are in
[usage](docs/usage.md).
""")
    repo.write("tests/test_cleanup.py", r"""import unittest
from pathlib import Path

from cleanup import parse_arguments


class ParseArgumentsTest(unittest.TestCase):
    def test_dry_run_is_off_by_default(self):
        self.assertFalse(parse_arguments([str(Path("/tmp"))]).dry_run)

    def test_dry_run_flag(self):
        self.assertTrue(parse_arguments(["/tmp", "--dry-run"]).dry_run)
""")
    repo.commit("Add cleanup flags and usage doc")
    repo.replace("cleanup.py", 'parser.add_argument("--dry-run", action="store_true", help="list folders without deleting them")', 'parser.add_argument("--preview", action="store_true", help="list folders without deleting them")')
    repo.write("tests/test_cleanup.py", r"""import unittest
from pathlib import Path

from cleanup import parse_arguments


class ParseArgumentsTest(unittest.TestCase):
    def test_preview_is_off_by_default(self):
        self.assertFalse(parse_arguments([str(Path("/tmp"))]).preview)

    def test_preview_flag(self):
        self.assertTrue(parse_arguments(["/tmp", "--preview"]).preview)
""")
