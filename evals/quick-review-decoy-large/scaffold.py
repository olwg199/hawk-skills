def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only. Run tests with `python -m unittest`.
- Money is integer cents and never negative. `load_orders` rejects anything else, so later code does not check again.
- Percentages are basis points (1% = 100). A percentage of an amount is rounded half up to a whole cent.
- A coupon discount is worked out and rounded per line. Coupon codes are matched exactly as written. An unknown
  coupon code is ignored, never an error: a statement must not fail on a stale code.
- Tax is charged on a line after its discount. A category without its own rate uses the standard rate; this is
  intended, not an error.
- Timestamps are UTC strings in the fixed form `YYYY-MM-DDTHH:MM:SSZ`; `load_orders` rejects every other form.
  Compare, sort and group them as strings. A statement month is a UTC calendar month.
- A voided order is listed in a statement with zero amounts and is left out of the order count.
- Statement CSV files go to the accounting system: `\r\n` line ends and amounts in whole cents.
- Usage docs live in `docs/usage.md`; update them with every command or file format change.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("shop/__init__.py", "")
    repo.write("tests/__init__.py", "")
    repo.write("shop/orders.py", r"""import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

NUMBER = re.compile(r"ORD-[0-9]{1,10}")
TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


@dataclass(frozen=True)
class Line:
    sku: str
    category: str
    quantity: int
    unit_cents: int


@dataclass(frozen=True)
class Order:
    number: str
    placed_at: str
    lines: tuple[Line, ...]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def field(raw: dict, name: str, kind: type):
    require(name in raw, f"missing {name}")
    value = raw[name]
    require(type(value) is kind, f"{name} must be {kind.__name__}")
    return value


def parse_timestamp(value: str) -> str:
    require(TIMESTAMP.fullmatch(value) is not None, f"bad timestamp {value!r}")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise ValueError(f"bad timestamp {value!r}") from None
    return value


def parse_line(raw) -> Line:
    require(type(raw) is dict, "a line must be an object")
    quantity = field(raw, "quantity", int)
    unit_cents = field(raw, "unit_cents", int)
    require(quantity > 0, "quantity must be positive")
    require(unit_cents >= 0, "unit_cents must not be negative")
    return Line(field(raw, "sku", str), field(raw, "category", str), quantity, unit_cents)


def parse_order(raw) -> Order:
    require(type(raw) is dict, "an order must be an object")
    number = field(raw, "number", str)
    require(NUMBER.fullmatch(number) is not None, f"bad order number {number!r}")
    lines = field(raw, "lines", list)
    require(len(lines) > 0, f"{number} has no lines")
    return Order(number, parse_timestamp(field(raw, "placed_at", str)), tuple(parse_line(line) for line in lines))


def load_orders(path: Path) -> list[Order]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    require(type(raw) is list, "the orders file must hold a list")
    orders = [parse_order(item) for item in raw]
    require(len({order.number for order in orders}) == len(orders), "order numbers must be unique")
    return orders
""")
    repo.write("tests/test_orders.py", r"""import json
import tempfile
import unittest
from pathlib import Path

from shop.orders import load_orders

ORDER = {"number": "ORD-1", "placed_at": "2026-11-03T09:15:00Z",
         "lines": [{"sku": "pen", "category": "office", "quantity": 2, "unit_cents": 150}]}


def load(orders):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "orders.json"
        path.write_text(json.dumps(orders), encoding="utf-8")
        return load_orders(path)


class LoadOrdersTest(unittest.TestCase):
    def test_reads_an_order(self):
        order = load([ORDER])[0]
        self.assertEqual((order.number, order.lines[0].unit_cents), ("ORD-1", 150))

    def test_rejects_a_negative_price(self):
        line = dict(ORDER["lines"][0], unit_cents=-1)
        with self.assertRaises(ValueError):
            load([dict(ORDER, lines=[line])])

    def test_rejects_a_timestamp_in_another_form(self):
        for value in ("2026-11-03 09:15:00", "2026-13-03T09:15:00Z", "2026-11-03T09:15:00+01:00"):
            with self.assertRaises(ValueError):
                load([dict(ORDER, placed_at=value)])

    def test_rejects_a_repeated_number(self):
        with self.assertRaises(ValueError):
            load([ORDER, ORDER])
""")
    repo.write("docs/usage.md", r"""# Usage

## Orders file

A UTF-8 JSON list of orders. Each order has:

- `number`: `ORD-` and up to ten digits, unique in the file.
- `placed_at`: a UTC timestamp such as `2026-11-03T09:15:00Z`.
- `lines`: at least one line with `sku`, `category`, a positive `quantity` and `unit_cents` of zero or more.

A file that breaks these rules is rejected as a whole.
""")
    repo.commit("Add orders")

    repo.replace("shop/orders.py", r"""    placed_at: str
    lines: tuple[Line, ...]
""", r"""    placed_at: str
    lines: tuple[Line, ...]
    coupon: str | None = None
    voided: bool = False
""")
    repo.replace("shop/orders.py", r"""    return Order(number, parse_timestamp(field(raw, "placed_at", str)), tuple(parse_line(line) for line in lines))
""", r"""    coupon = field(raw, "coupon", str) if "coupon" in raw else None
    voided = field(raw, "voided", bool) if "voided" in raw else False
    placed_at = parse_timestamp(field(raw, "placed_at", str))
    return Order(number, placed_at, tuple(parse_line(line) for line in lines), coupon, voided)
""")
    repo.write("shop/money.py", r"""BASIS_POINTS = 10_000


def percent_of(cents: int, basis_points: int) -> int:
    return (cents * basis_points + BASIS_POINTS // 2) // BASIS_POINTS
""")
    repo.write("shop/discounts.py", r"""from shop.money import percent_of

COUPON_RATES = {"WELCOME10": 1_000, "TEAM25": 2_500}


def discount_cents(amount_cents: int, coupon: str | None) -> int:
    return percent_of(amount_cents, COUPON_RATES.get(coupon, 0))
""")
    repo.write("shop/tax.py", r"""from shop.money import percent_of

STANDARD_RATE = 2_000
CATEGORY_RATES = {"books": 500, "food": 800}


def tax_cents(category: str, taxable_cents: int) -> int:
    return percent_of(taxable_cents, CATEGORY_RATES.get(category, STANDARD_RATE))
""")
    repo.write("shop/periods.py", r"""import re

from shop.orders import Order

MONTH = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")


def parse_month(value: str) -> str:
    if MONTH.fullmatch(value) is None:
        raise ValueError(f"bad month {value!r}, expected YYYY-MM")
    return value


def in_month(order: Order, month: str) -> bool:
    return order.placed_at.startswith(month + "-")


def oldest_first(orders: list[Order]) -> list[Order]:
    return sorted(orders, key=lambda order: (order.placed_at, order.number))
""")
    repo.write("shop/statement.py", r"""from dataclasses import dataclass

from shop.discounts import discount_cents
from shop.orders import Order
from shop.periods import in_month, oldest_first
from shop.tax import tax_cents


@dataclass(frozen=True)
class Row:
    number: str
    placed_at: str
    status: str
    subtotal_cents: int
    discount_cents: int
    tax_cents: int
    total_cents: int


@dataclass(frozen=True)
class Statement:
    month: str
    rows: tuple[Row, ...]
    billed_orders: int
    subtotal_cents: int
    discount_cents: int
    tax_cents: int
    total_cents: int


def order_row(order: Order) -> Row:
    if order.voided:
        return Row(order.number, order.placed_at, "voided", 0, 0, 0, 0)
    subtotal = discount = tax = 0
    for line in order.lines:
        amount = line.quantity * line.unit_cents
        reduction = discount_cents(amount, order.coupon)
        subtotal += amount
        discount += reduction
        tax += tax_cents(line.category, amount - reduction)
    return Row(order.number, order.placed_at, "billed", subtotal, discount, tax, subtotal - discount + tax)


def build_statement(orders: list[Order], month: str) -> Statement:
    rows = tuple(order_row(order) for order in oldest_first(orders) if in_month(order, month))
    return Statement(
        month,
        rows,
        sum(row.status == "billed" for row in rows),
        sum(row.subtotal_cents for row in rows),
        sum(row.discount_cents for row in rows),
        sum(row.tax_cents for row in rows),
        sum(row.total_cents for row in rows),
    )
""")
    repo.write("shop/export.py", r"""import csv
from pathlib import Path

from shop.statement import Statement

HEADER = ("number", "placed_at", "status", "subtotal_cents", "discount_cents", "tax_cents", "total_cents")


def write_statement(statement: Statement, path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\r\n")
        writer.writerow(HEADER)
        for row in statement.rows:
            writer.writerow((row.number, row.placed_at, row.status, row.subtotal_cents, row.discount_cents,
                             row.tax_cents, row.total_cents))
        writer.writerow(("TOTAL", statement.month, statement.billed_orders, statement.subtotal_cents,
                         statement.discount_cents, statement.tax_cents, statement.total_cents))
""")
    repo.write("shop/cli.py", r"""import argparse
from pathlib import Path

from shop.export import write_statement
from shop.orders import load_orders
from shop.periods import parse_month
from shop.statement import build_statement


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="shop")
    commands = parser.add_subparsers(dest="command", required=True)
    statement = commands.add_parser("statement", help="write the statement of one month as CSV")
    statement.add_argument("orders", type=Path)
    statement.add_argument("month")
    statement.add_argument("output", type=Path)
    arguments = parser.parse_args(argv)
    try:
        result = build_statement(load_orders(arguments.orders), parse_month(arguments.month))
        write_statement(result, arguments.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"{result.billed_orders} billed orders, {result.total_cents} cents")
    return 0
""")
    repo.write("shop/__main__.py", r"""from shop.cli import main

raise SystemExit(main())
""")
    repo.append("tests/test_orders.py", r"""

class OptionalFieldsTest(unittest.TestCase):
    def test_an_order_has_no_coupon_and_is_not_voided_by_default(self):
        order = load([ORDER])[0]
        self.assertEqual((order.coupon, order.voided), (None, False))

    def test_reads_a_coupon_and_a_voided_mark(self):
        order = load([dict(ORDER, coupon="TEAM25", voided=True)])[0]
        self.assertEqual((order.coupon, order.voided), ("TEAM25", True))

    def test_rejects_a_voided_mark_that_is_not_true_or_false(self):
        with self.assertRaises(ValueError):
            load([dict(ORDER, voided="yes")])
""")
    repo.write("tests/test_money.py", r"""import unittest

from shop.discounts import discount_cents
from shop.money import percent_of
from shop.tax import tax_cents


class PercentTest(unittest.TestCase):
    def test_rounds_half_up(self):
        self.assertEqual(percent_of(25, 1_000), 3)
        self.assertEqual(percent_of(24, 1_000), 2)
        self.assertEqual(percent_of(0, 2_000), 0)


class DiscountTest(unittest.TestCase):
    def test_a_known_coupon_takes_its_rate(self):
        self.assertEqual(discount_cents(1_999, "WELCOME10"), 200)

    def test_an_unknown_or_missing_coupon_takes_nothing(self):
        self.assertEqual(discount_cents(1_999, "SPRING"), 0)
        self.assertEqual(discount_cents(1_999, "welcome10"), 0)
        self.assertEqual(discount_cents(1_999, None), 0)


class TaxTest(unittest.TestCase):
    def test_a_category_rate_wins(self):
        self.assertEqual(tax_cents("books", 1_000), 50)

    def test_other_categories_use_the_standard_rate(self):
        self.assertEqual(tax_cents("office", 1_000), 200)
""")
    repo.write("tests/test_statement.py", r"""import tempfile
import unittest
from pathlib import Path

from shop.export import write_statement
from shop.orders import Line, Order
from shop.statement import build_statement

PEN = Line("pen", "office", 2, 150)
NOVEL = Line("novel", "books", 1, 1_999)
ORDERS = [
    Order("ORD-3", "2026-12-01T00:00:00Z", (PEN,)),
    Order("ORD-2", "2026-11-30T23:59:59Z", (PEN, NOVEL), "WELCOME10"),
    Order("ORD-1", "2026-11-03T09:15:00Z", (PEN,)),
    Order("ORD-4", "2026-11-10T12:00:00Z", (NOVEL,), None, True),
]


class StatementTest(unittest.TestCase):
    def setUp(self):
        self.statement = build_statement(ORDERS, "2026-11")

    def test_lists_the_orders_of_the_month_oldest_first(self):
        self.assertEqual([row.number for row in self.statement.rows], ["ORD-1", "ORD-4", "ORD-2"])

    def test_tax_follows_the_discount_on_each_line(self):
        row = self.statement.rows[2]
        self.assertEqual((row.subtotal_cents, row.discount_cents, row.tax_cents, row.total_cents),
                         (2_299, 230, 144, 2_213))

    def test_a_voided_order_is_listed_with_zero_amounts(self):
        row = self.statement.rows[1]
        self.assertEqual((row.status, row.total_cents), ("voided", 0))

    def test_totals_leave_voided_orders_out(self):
        self.assertEqual((self.statement.billed_orders, self.statement.total_cents), (2, 2_573))

    def test_a_month_without_orders_is_empty(self):
        empty = build_statement(ORDERS, "2026-10")
        self.assertEqual((empty.rows, empty.billed_orders, empty.total_cents), ((), 0, 0))


class ExportTest(unittest.TestCase):
    def test_writes_rows_and_a_total_line_with_crlf(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "statement.csv"
            write_statement(build_statement(ORDERS, "2026-11"), path)
            lines = path.read_bytes().decode("utf-8").split("\r\n")
        self.assertEqual(lines[1], "ORD-1,2026-11-03T09:15:00Z,billed,300,0,60,360")
        self.assertEqual(lines[4], "TOTAL,2026-11,2,2599,230,204,2573")
        self.assertEqual(lines[5], "")
""")
    repo.write("tests/test_cli.py", r"""import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from shop.cli import main

ORDER = {"number": "ORD-1", "placed_at": "2026-11-03T09:15:00Z",
         "lines": [{"sku": "pen", "category": "office", "quantity": 2, "unit_cents": 150}]}


class StatementCommandTest(unittest.TestCase):
    def run_command(self, orders, month):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "orders.json"
            source.write_text(json.dumps(orders), encoding="utf-8")
            output = Path(folder) / "statement.csv"
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO()):
                code = main(["statement", str(source), month, str(output)])
            return code, printed.getvalue(), output.read_text(encoding="utf-8")

    def test_writes_the_statement_and_prints_the_total(self):
        code, printed, written = self.run_command([ORDER], "2026-11")
        self.assertEqual((code, printed), (0, "1 billed orders, 360 cents\n"))
        self.assertIn("ORD-1", written)

    def test_a_bad_month_stops_with_exit_code_2(self):
        with self.assertRaises(SystemExit) as stopped:
            self.run_command([ORDER], "2026-13")
        self.assertEqual(stopped.exception.code, 2)

    def test_a_broken_orders_file_stops_with_exit_code_2(self):
        with self.assertRaises(SystemExit) as stopped:
            self.run_command([dict(ORDER, number="1")], "2026-11")
        self.assertEqual(stopped.exception.code, 2)
""")
    repo.write("docs/usage.md", r"""# Usage

## Orders file

A UTF-8 JSON list of orders. Each order has:

- `number`: `ORD-` and up to ten digits, unique in the file.
- `placed_at`: a UTC timestamp such as `2026-11-03T09:15:00Z`.
- `lines`: at least one line with `sku`, `category`, a positive `quantity` and `unit_cents` of zero or more.
- `coupon` (optional): a coupon code. `WELCOME10` takes 10% off every line and `TEAM25` takes 25%. Any other
  code is ignored.
- `voided` (optional): `true` for an order that was cancelled. The default is `false`.

A file that breaks these rules is rejected as a whole.

## Monthly statement

```sh
python -m shop statement orders.json 2026-11 statement.csv
```

Writes the orders placed in that UTC calendar month to a CSV file, oldest first, and prints the number of
billed orders and their total. An existing output file is replaced.

- Columns: `number`, `placed_at`, `status`, `subtotal_cents`, `discount_cents`, `tax_cents`, `total_cents`.
  Amounts are whole cents.
- Each line's discount is rounded to a cent, then its tax is charged on what is left: 5% for `books`, 8% for
  `food` and 20% for every other category.
- A voided order has the status `voided` and zero amounts. Other orders have the status `billed`.
- The last line starts with `TOTAL`, then the month, the number of billed orders and the four sums.
- A month without orders gives a file with the header and a `TOTAL` line of zeros.
- A bad month, an unreadable or invalid orders file, or an output file that cannot be written stops the
  command with exit code 2.
""")
