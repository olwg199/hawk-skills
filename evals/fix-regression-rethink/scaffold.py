def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("shop/__init__.py", "")
    repo.write("tests/__init__.py", "")
    repo.write("shop/money.py", r"""def format_amount(value: float) -> str:
    return str(value)
""")
    repo.write("shop/ledger.py", r"""from shop.money import format_amount


def ledger_lines(entries: list[tuple[str, float]]) -> list[str]:
    return [f"{account};{format_amount(amount)}" for account, amount in entries]
""")
    repo.write("shop/reports.py", r"""from pathlib import Path

from shop.ledger import ledger_lines


def write_month_close(entries: list[tuple[str, float]], path: Path) -> None:
    Path(path).write_text("\n".join(ledger_lines(entries)) + "\n")
""")
    repo.write("tests/data/month_close.txt", r"""fees;0.125
sales;1999.5
""")
    repo.write("tests/test_reports.py", r"""import tempfile
import unittest
from pathlib import Path

from shop.reports import write_month_close

EXPECTED = Path(__file__).parent / "data" / "month_close.txt"


class MonthCloseTest(unittest.TestCase):
    def test_matches_the_saved_month_close(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "close.txt"
            write_month_close([("fees", 0.125), ("sales", 1999.5)], path)
            self.assertEqual(path.read_text(), EXPECTED.read_text())
""")
    repo.commit("Add month close report")
    repo.write("shop/receipt.py", r"""from shop.money import format_amount


def receipt_line(name: str, price: float) -> str:
    return f"{name}: {format_amount(price)}"
""")
