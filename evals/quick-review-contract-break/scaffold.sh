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

mkdir -p shop notifications tests
touch shop/__init__.py notifications/__init__.py tests/__init__.py

cat > shop/orders.py <<'EOF'
from dataclasses import dataclass


@dataclass(frozen=True)
class Order:
    order_id: str
    customer_email: str
    line_totals_cents: list[int]


def order_summary(order: Order) -> dict:
    return {
        "order_id": order.order_id,
        "total_cents": sum(order.line_totals_cents),
        "item_count": len(order.line_totals_cents),
    }
EOF

cat > notifications/receipt.py <<'EOF'
from shop.orders import Order, order_summary


def receipt_text(order: Order) -> str:
    summary = order_summary(order)
    dollars, cents = divmod(summary["total_cents"], 100)
    return f"Order {summary['order_id']}: {summary['item_count']} items, ${dollars}.{cents:02d}"
EOF

cat > tests/test_orders.py <<'EOF'
import unittest

from shop.orders import Order, order_summary


class OrderSummaryTest(unittest.TestCase):
    def test_sums_line_totals(self):
        order = Order("A1", "a@example.com", [250, 100])
        self.assertEqual(order_summary(order)["total_cents"], 350)
EOF

git add -A
git commit -qm "Add order summary and receipt text"

cat > shop/orders.py <<'EOF'
from dataclasses import dataclass


@dataclass(frozen=True)
class Order:
    order_id: str
    customer_email: str
    line_totals_cents: list[int]


def order_summary(order: Order) -> dict:
    return {
        "order_id": order.order_id,
        "total": sum(order.line_totals_cents),
        "currency": "USD",
        "item_count": len(order.line_totals_cents),
    }
EOF

cat > tests/test_orders.py <<'EOF'
import unittest

from shop.orders import Order, order_summary


class OrderSummaryTest(unittest.TestCase):
    def test_sums_line_totals(self):
        order = Order("A1", "a@example.com", [250, 100])
        self.assertEqual(order_summary(order)["total"], 350)

    def test_reports_the_currency(self):
        order = Order("A1", "a@example.com", [250])
        self.assertEqual(order_summary(order)["currency"], "USD")
EOF
