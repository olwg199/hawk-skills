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
    repo.append("shop/cart.py", r"""

def item_count(lines: list[Line]) -> int:
    return sum(line.quantity for line in lines)
""")
    repo.append("tests/test_cart.py", r"""

class ItemCountTest(unittest.TestCase):
    def test_counts_quantities_not_lines(self):
        lines = [Line("a", 250, 2), Line("b", 100, 3)]
        self.assertEqual(item_count(lines), 5)

    def test_an_empty_cart_has_no_items(self):
        self.assertEqual(item_count([]), 0)
""")
    repo.replace("tests/test_cart.py", "from shop.cart import Line, subtotal_cents", "from shop.cart import Line, item_count, subtotal_cents")
