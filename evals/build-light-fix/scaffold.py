AGENTS = """# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
- Prices are in cents as integers. Orders from 50.00 ship free.
"""

SHIPPING = """FREE_SHIPPING_FROM_CENTS = 5000


def shipping_cents(total_cents: int) -> int:
    return 0 if total_cents > FREE_SHIPPING_FROM_CENTS else 499
"""

TESTS = """import unittest

from shop.shipping import shipping_cents


class ShippingTest(unittest.TestCase):
    def test_small_and_large_orders(self):
        self.assertEqual(shipping_cents(1000), 499)
        self.assertEqual(shipping_cents(9000), 0)
"""


def build(repo):
    repo.write(".gitignore", "__pycache__/\n")
    repo.write("AGENTS.md", AGENTS)
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("shop/__init__.py", "")
    repo.write("shop/shipping.py", SHIPPING)
    repo.write("tests/__init__.py", "")
    repo.write("tests/test_shipping.py", TESTS)
    repo.commit("Add shipping")
