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

cat > shop/billing.py <<'EOF'
from shop.cart import Line, subtotal_cents


def discounted_total_cents(lines: list[Line], discount_percent: int) -> int:
    if not 0 <= discount_percent <= 100:
        raise ValueError("discount_percent must be between 0 and 100")
    subtotal = subtotal_cents(lines)
    discount = subtotal * discount_percent // 100
    return subtotal + discount
EOF

cat > tests/test_billing.py <<'EOF'
import unittest

from shop.billing import discounted_total_cents
from shop.cart import Line


class DiscountedTotalTest(unittest.TestCase):
    def test_rejects_a_discount_above_one_hundred_percent(self):
        with self.assertRaises(ValueError):
            discounted_total_cents([Line("a", 100, 1)], 150)
EOF
