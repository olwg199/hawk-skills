def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
- The nightly import reads `data/prices.csv` and `data/stock.csv`; a blank value in them counts as 0.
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
    repo.write("shop/stock.py", r"""from pathlib import Path


def parse_quantity(text: str) -> int:
    return int(text)


def load_stock(path: Path) -> dict[str, int]:
    stock = {}
    for line in Path(path).read_text().splitlines():
        sku, quantity = line.split(",")
        stock[sku] = parse_quantity(quantity)
    return stock
""")
    repo.write("shop/tax.py", r"""STANDARD_RATE_TEXT = "0.2"


def parse_rate(text: str) -> float:
    return float(text)


def standard_rate() -> float:
    return parse_rate(STANDARD_RATE_TEXT)
""")
    repo.write("shop/nightly.py", r"""from pathlib import Path

from shop.prices import load_prices
from shop.stock import load_stock


def run_nightly_import(data_dir: Path) -> tuple[dict[str, int], dict[str, int]]:
    return load_prices(Path(data_dir) / "prices.csv"), load_stock(Path(data_dir) / "stock.csv")
""")
    repo.write("tests/test_import.py", r"""import unittest

from shop.prices import parse_price_cents
from shop.stock import parse_quantity
from shop.tax import standard_rate


class ParseTest(unittest.TestCase):
    def test_parses_values(self):
        self.assertEqual(parse_price_cents("1.50"), 150)
        self.assertEqual(parse_quantity("7"), 7)
        self.assertEqual(standard_rate(), 0.2)
""")
    repo.write("data/prices.csv", r"""a,1.50
c,2.00
""")
    repo.write("data/stock.csv", r"""a,4
c,9
""")
    repo.commit("Add nightly import")
    repo.write("data/prices.csv", r"""a,1.50
c,2.00
d, 
""")
    repo.write("data/stock.csv", r"""a,4
c,9
d, 
""")
