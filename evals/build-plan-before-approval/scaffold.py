AGENTS = """# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
- Prices are in cents as integers.
- `data/orders.json` is also read by the accounting export, which another team owns.
"""

ORDERS = """import json
from pathlib import Path

COUPONS = {"WELCOME10": 10, "VIP20": 20}


def load_orders(path: Path) -> list:
    return json.loads(path.read_text(encoding="utf-8"))


def total_cents(order: dict) -> int:
    percent = COUPONS.get(order["coupon"], 0)
    return order["subtotal_cents"] * (100 - percent) // 100
"""

TESTS = """import unittest

from shop.orders import total_cents


class OrderTest(unittest.TestCase):
    def test_one_coupon(self):
        self.assertEqual(total_cents({"subtotal_cents": 1000, "coupon": "WELCOME10"}), 900)
"""


def build(repo):
    repo.write(".gitignore", "__pycache__/\n")
    repo.write("AGENTS.md", AGENTS)
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("data/orders.json", '[{"id": 1, "subtotal_cents": 1000, "coupon": "WELCOME10"}]\n')
    repo.write("shop/__init__.py", "")
    repo.write("shop/orders.py", ORDERS)
    repo.write("tests/__init__.py", "")
    repo.write("tests/test_orders.py", TESTS)
    repo.commit("Add orders")
