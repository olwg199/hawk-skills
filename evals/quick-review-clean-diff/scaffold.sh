#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'EOF'
# Project instructions

- Python 3.11, standard library only.
- Prices are in cents as integers.
EOF

printf '@AGENTS.md\n' > CLAUDE.md

mkdir -p shop tests
touch shop/__init__.py tests/__init__.py

cat > shop/cart.py <<'EOF'
from dataclasses import dataclass


@dataclass(frozen=True)
class Line:
    sku: str
    unit_price_cents: int
    quantity: int


def subtotal_cents(lines: list[Line]) -> int:
    return sum(line.unit_price_cents * line.quantity for line in lines)
EOF

cat > tests/test_cart.py <<'EOF'
import unittest

from shop.cart import Line, subtotal_cents


class SubtotalTest(unittest.TestCase):
    def test_sums_every_line(self):
        lines = [Line("a", 250, 2), Line("b", 100, 1)]
        self.assertEqual(subtotal_cents(lines), 600)
EOF

git add -A
git commit -qm "Add cart subtotal"

cat >> shop/cart.py <<'EOF'


def item_count(lines: list[Line]) -> int:
    return sum(line.quantity for line in lines)
EOF

cat >> tests/test_cart.py <<'EOF'


class ItemCountTest(unittest.TestCase):
    def test_counts_quantities_not_lines(self):
        lines = [Line("a", 250, 2), Line("b", 100, 3)]
        self.assertEqual(item_count(lines), 5)

    def test_an_empty_cart_has_no_items(self):
        self.assertEqual(item_count([]), 0)
EOF

sed -i.bak 's/from shop.cart import Line, subtotal_cents/from shop.cart import Line, item_count, subtotal_cents/' tests/test_cart.py
rm tests/test_cart.py.bak
