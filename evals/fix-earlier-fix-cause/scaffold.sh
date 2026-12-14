#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'AGENTS'
# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
- Prices are stored in cents as integers; a missing price counts as 0.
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

cat > tests/test_prices.py <<'PY'
import unittest

from shop.prices import parse_price_cents


class ParsePriceTest(unittest.TestCase):
    def test_converts_to_cents(self):
        self.assertEqual(parse_price_cents("1.50"), 150)
PY

printf 'a,1.50\nc,2.00\n' > data/prices.csv

git add -A
git commit -qm "Add price import"

cat > shop/prices.py <<'PY'
from pathlib import Path


def parse_price_cents(text: str) -> int:
    if text == "":
        return 0
    return round(float(text) * 100)


def load_prices(path: Path) -> dict[str, int]:
    prices = {}
    for line in Path(path).read_text().splitlines():
        sku, price = line.split(",")
        prices[sku] = parse_price_cents(price)
    return prices
PY

printf 'a,1.50\nb,\nc,2.00\nd, \n' > data/prices.csv
