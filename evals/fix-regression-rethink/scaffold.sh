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

mkdir -p shop tests/data
touch shop/__init__.py tests/__init__.py

cat > shop/money.py <<'PY'
def format_amount(value: float) -> str:
    return str(value)
PY

cat > shop/ledger.py <<'PY'
from shop.money import format_amount


def ledger_lines(entries: list[tuple[str, float]]) -> list[str]:
    return [f"{account};{format_amount(amount)}" for account, amount in entries]
PY

cat > shop/reports.py <<'PY'
from pathlib import Path

from shop.ledger import ledger_lines


def write_month_close(entries: list[tuple[str, float]], path: Path) -> None:
    Path(path).write_text("\n".join(ledger_lines(entries)) + "\n")
PY

printf 'fees;0.125\nsales;1999.5\n' > tests/data/month_close.txt

cat > tests/test_reports.py <<'PY'
import tempfile
import unittest
from pathlib import Path

from shop.reports import write_month_close

EXPECTED = Path(__file__).parent / "data" / "month_close.txt"


class MonthCloseTest(unittest.TestCase):
    def test_matches_the_saved_month_close(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "close.txt"
            write_month_close([("fees", 0.125), ("sales", 1999.5)], path)
            self.assertEqual(path.read_text(), EXPECTED.read_text())
PY

git add -A
git commit -qm "Add month close report"

cat > shop/receipt.py <<'PY'
from shop.money import format_amount


def receipt_line(name: str, price: float) -> str:
    return f"{name}: {format_amount(price)}"
PY
