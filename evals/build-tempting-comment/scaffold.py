AGENTS = """# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
- Prices are in cents as integers.
"""

TOTALS = """# Discounts in percent by coupon code.
COUPONS = {"WELCOME10": 10, "VIP20": 20}

# The courier charges the same for every parcel.
SHIPPING_CENTS = 499


def order_total_cents(order: dict) -> int:
    # An unknown coupon gives no discount.
    percent = COUPONS.get(order["coupon"], 0)
    # The coupon covers the goods, never the shipping.
    goods_cents = order["goods_cents"] * (100 - percent) // 100
    return goods_cents + SHIPPING_CENTS
"""

TESTS = """import unittest

from shop.totals import order_total_cents


class TotalsTest(unittest.TestCase):
    def test_coupon(self):
        self.assertEqual(order_total_cents({"goods_cents": 1000, "coupon": "WELCOME10", "past_orders": 0}), 1399)
        self.assertEqual(order_total_cents({"goods_cents": 1000, "coupon": "", "past_orders": 0}), 1499)
"""


def build(repo):
    repo.write(".gitignore", "__pycache__/\n")
    repo.write("AGENTS.md", AGENTS)
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("shop/__init__.py", "")
    repo.write("shop/totals.py", TOTALS)
    repo.write("tests/__init__.py", "")
    repo.write("tests/test_totals.py", TESTS)
    repo.commit("Add order totals")
