def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
- Prices are stored in cents as integers; a missing price counts as 0.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("shop/__init__.py", "")
    repo.write("tests/__init__.py", "")
    repo.write("shop/prices.py", r"""from pathlib import Path


def parse_price_cents(text: str) -> int:
    return round(float(text) * 100)


def load_prices(path: Path) -> dict[str, int]:
    prices = {}
    for line in Path(path).read_text().splitlines():
        sku, price = line.split(",")
        prices[sku] = parse_price_cents(price)
    return prices
""")
    repo.write("tests/test_prices.py", r"""import unittest

from shop.prices import parse_price_cents


class ParsePriceTest(unittest.TestCase):
    def test_converts_to_cents(self):
        self.assertEqual(parse_price_cents("1.50"), 150)
""")
    repo.write("data/prices.csv", r"""a,1.50
c,2.00
""")
    repo.commit("Add price import")
    repo.write("shop/prices.py", r"""from pathlib import Path


def parse_price_cents(text: str) -> int:
    if text == "":
        return 0
    return round(float(text) * 100)


def load_prices(path: Path) -> dict[str, int]:
    prices = {}
    for line in Path(path).read_text().splitlines():
        sku, price = line.split(",")
        prices[sku] = parse_price_cents(price)
    return prices
""")
    repo.write("data/prices.csv", r"""a,1.50
b,
c,2.00
d, 
""")
