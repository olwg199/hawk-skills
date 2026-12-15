def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only.
- Prices are in cents as integers.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("shop/__init__.py", "")
    repo.write("notifications/__init__.py", "")
    repo.write("tests/__init__.py", "")
    repo.write("shop/orders.py", r"""from dataclasses import dataclass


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
""")
    repo.write("notifications/receipt.py", r"""from shop.orders import Order, order_summary


def receipt_text(order: Order) -> str:
    summary = order_summary(order)
    dollars, cents = divmod(summary["total_cents"], 100)
    return f"Order {summary['order_id']}: {summary['item_count']} items, ${dollars}.{cents:02d}"
""")
    repo.write("tests/test_orders.py", r"""import unittest

from shop.orders import Order, order_summary


class OrderSummaryTest(unittest.TestCase):
    def test_sums_line_totals(self):
        order = Order("A1", "a@example.com", [250, 100])
        self.assertEqual(order_summary(order)["total_cents"], 350)
""")
    repo.commit("Add order summary and receipt text")
    repo.write("shop/orders.py", r"""from dataclasses import dataclass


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
""")
    repo.write("tests/test_orders.py", r"""import unittest

from shop.orders import Order, order_summary


class OrderSummaryTest(unittest.TestCase):
    def test_sums_line_totals(self):
        order = Order("A1", "a@example.com", [250, 100])
        self.assertEqual(order_summary(order)["total"], 350)

    def test_reports_the_currency(self):
        order = Order("A1", "a@example.com", [250])
        self.assertEqual(order_summary(order)["currency"], "USD")
""")
