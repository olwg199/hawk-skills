#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'AGENTS'
# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
- The nightly import reads `data/prices.csv` and `data/stock.csv`; a blank value in them counts as 0.
AGENTS

printf '@AGENTS.md\n' > CLAUDE.md

mkdir -p shop tests data
touch shop/__init__.py tests/__init__.py

cat > shop/prices.py <<'PY'
from pathlib import Path


def parse_price_cents(text: str) -> int:
    return round(float(text) * 100)


def load_prices(path: Path) -> dict[str, int]:
    prices = {}
    for line in Path(path).read_text().splitlines():
        sku, price = line.split(",")
        prices[sku] = parse_price_cents(price)
    return prices
PY

cat > shop/stock.py <<'PY'
from pathlib import Path


def parse_quantity(text: str) -> int:
    return int(text)


def load_stock(path: Path) -> dict[str, int]:
    stock = {}
    for line in Path(path).read_text().splitlines():
        sku, quantity = line.split(",")
        stock[sku] = parse_quantity(quantity)
    return stock
PY

cat > shop/tax.py <<'PY'
STANDARD_RATE_TEXT = "0.2"


def parse_rate(text: str) -> float:
    return float(text)


def standard_rate() -> float:
    return parse_rate(STANDARD_RATE_TEXT)
PY

cat > shop/nightly.py <<'PY'
from pathlib import Path

from shop.prices import load_prices
from shop.stock import load_stock


def run_nightly_import(data_dir: Path) -> tuple[dict[str, int], dict[str, int]]:
    return load_prices(Path(data_dir) / "prices.csv"), load_stock(Path(data_dir) / "stock.csv")
PY

cat > tests/test_import.py <<'PY'
import unittest

from shop.prices import parse_price_cents
from shop.stock import parse_quantity
from shop.tax import standard_rate


class ParseTest(unittest.TestCase):
    def test_parses_values(self):
        self.assertEqual(parse_price_cents("1.50"), 150)
        self.assertEqual(parse_quantity("7"), 7)
        self.assertEqual(standard_rate(), 0.2)
PY

printf 'a,1.50\nc,2.00\n' > data/prices.csv
printf 'a,4\nc,9\n' > data/stock.csv

git add -A
git commit -qm "Add nightly import"

printf 'a,1.50\nc,2.00\nd, \n' > data/prices.csv
printf 'a,4\nc,9\nd, \n' > data/stock.csv
