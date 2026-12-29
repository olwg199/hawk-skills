AGENTS = """# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
- Prices are in cents as integers.
- Docs index: `docs/README.md`.
"""

SHIPPING = """FREE_SHIPPING_FROM_CENTS = 5000


def shipping_cents(total_cents: int) -> int:
    return 0 if total_cents >= FREE_SHIPPING_FROM_CENTS else 499
"""

SHIPPING_DOC = """# Shipping

How the shop charges for shipping.

- Orders from 50.00 ship free.
- Smaller orders pay a flat 4.99.
- Shipping is charged once per order, whatever the number of parcels.
"""

CHECKOUT = """# Checkout

How the shop takes an order from cart to payment.

- Prices are fixed when the checkout starts.
- Orders from 50.00 ship free.
- Payment is taken after the address is confirmed.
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
    repo.write("docs/README.md", "# Docs\n\n- [Shipping](shipping.md): what an order pays for shipping.\n"
               "- [Checkout](checkout.md): the steps from cart to payment.\n")
    repo.write("docs/shipping.md", SHIPPING_DOC)
    repo.write("docs/checkout.md", CHECKOUT)
    repo.write("shop/__init__.py", "")
    repo.write("shop/shipping.py", SHIPPING)
    repo.write("tests/__init__.py", "")
    repo.write("tests/test_shipping.py", TESTS)
    repo.commit("Add shipping")
