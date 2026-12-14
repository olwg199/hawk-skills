#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'AGENTS'
# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
AGENTS

printf '@AGENTS.md\n' > CLAUDE.md

mkdir -p shop tests
touch shop/__init__.py tests/__init__.py

cat > shop/money.py <<'PY'
def format_amount(value: float) -> str:
    return str(value)
PY

cat > shop/export.py <<'PY'
from shop.money import format_amount


def export_row(sku: str, price: float) -> str:
    return f"{sku},{format_amount(price)}"
PY

cat > tests/test_export.py <<'PY'
import unittest

from shop.export import export_row


class ExportRowTest(unittest.TestCase):
    def test_keeps_full_precision(self):
        self.assertEqual(export_row("a", 0.125), "a,0.125")
PY

git add -A
git commit -qm "Add CSV export"

cat > shop/receipt.py <<'PY'
from shop.money import format_amount


def receipt_line(name: str, price: float) -> str:
    return f"{name}: {format_amount(price)}"
PY
