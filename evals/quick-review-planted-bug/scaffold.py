def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only.
- Prices are in cents as integers.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("shop/__init__.py", "")
    repo.write("tests/__init__.py", "")
    repo.write("shop/cart.py", r"""from dataclasses import dataclass


@dataclass(frozen=True)
class Line:
    sku: str
    unit_price_cents: int
    quantity: int


def subtotal_cents(lines: list[Line]) -> int:
    return sum(line.unit_price_cents * line.quantity for line in lines)
""")
    repo.write("tests/test_cart.py", r"""import unittest

from shop.cart import Line, subtotal_cents


class SubtotalTest(unittest.TestCase):
    def test_sums_every_line(self):
        lines = [Line("a", 250, 2), Line("b", 100, 1)]
        self.assertEqual(subtotal_cents(lines), 600)
""")
    repo.commit("Add cart subtotal")
    repo.write("shop/billing.py", r"""from shop.cart import Line, subtotal_cents


def discounted_total_cents(lines: list[Line], discount_percent: int) -> int:
    if not 0 <= discount_percent <= 100:
        raise ValueError("discount_percent must be between 0 and 100")
    subtotal = subtotal_cents(lines)
    discount = subtotal * discount_percent // 100
    return subtotal + discount
""")
    repo.write("tests/test_billing.py", r"""import unittest

from shop.billing import discounted_total_cents
from shop.cart import Line


class DiscountedTotalTest(unittest.TestCase):
    def test_rejects_a_discount_above_one_hundred_percent(self):
        with self.assertRaises(ValueError):
            discounted_total_cents([Line("a", 100, 1)], 150)
""")
