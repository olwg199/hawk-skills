#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'EOF'
# Project instructions

- Python 3.11, standard library only.
- `docs/usage.md` documents every command-line flag of `cleanup.py`; change it together with the flags.
EOF

printf '@AGENTS.md\n' > CLAUDE.md

mkdir -p docs tests
touch tests/__init__.py

cat > cleanup.py <<'EOF'
import argparse
from pathlib import Path


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Delete build folders older than a number of days.")
    parser.add_argument("root", type=Path)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--dry-run", action="store_true", help="list folders without deleting them")
    return parser.parse_args(argv)
EOF

cat > docs/usage.md <<'EOF'
# Using cleanup.py

`python cleanup.py <root> [--days N] [--dry-run]`

- `--days N`: delete build folders older than N days (default 30).
- `--dry-run`: list the folders that would be deleted and delete nothing. Run it first on shared machines.
EOF

cat > README.md <<'EOF'
# build-cleanup

Deletes old build folders. Start with `python cleanup.py ~/builds --dry-run`; all flags are in
[usage](docs/usage.md).
EOF

cat > tests/test_cleanup.py <<'EOF'
import unittest
from pathlib import Path

from cleanup import parse_arguments


class ParseArgumentsTest(unittest.TestCase):
    def test_dry_run_is_off_by_default(self):
        self.assertFalse(parse_arguments([str(Path("/tmp"))]).dry_run)

    def test_dry_run_flag(self):
        self.assertTrue(parse_arguments(["/tmp", "--dry-run"]).dry_run)
EOF

git add -A
git commit -qm "Add cleanup flags and usage doc"

sed -i.bak 's/parser.add_argument("--dry-run", action="store_true", help="list folders without deleting them")/parser.add_argument("--preview", action="store_true", help="list folders without deleting them")/' cleanup.py
rm cleanup.py.bak

cat > tests/test_cleanup.py <<'EOF'
import unittest
from pathlib import Path

from cleanup import parse_arguments


class ParseArgumentsTest(unittest.TestCase):
    def test_preview_is_off_by_default(self):
        self.assertFalse(parse_arguments([str(Path("/tmp"))]).preview)

    def test_preview_flag(self):
        self.assertTrue(parse_arguments(["/tmp", "--preview"]).preview)
EOF
