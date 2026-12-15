def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only.
- Prices are in cents as integers.
- Page numbers in the API are 1-based: page 1 is the first page.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    models = r"""@dataclass(frozen=True)
class Item:
    sku: str
    name: str
    category: str
    price_cents: int
    quantity: int
    reorder_level: int = 5


@dataclass
class Warehouse:
    code: str
    city: str
    items: dict[str, Item] = field(default_factory=dict)
"""
    repository = r"""class InventoryRepository:
    def __init__(self, warehouse: Warehouse):
        self.warehouse = warehouse

    def add(self, item: Item) -> None:
        if item.sku in self.warehouse.items:
            raise ValueError(f"duplicate sku {item.sku}")
        self.warehouse.items[item.sku] = item

    def get(self, sku: str) -> Item | None:
        return self.warehouse.items.get(sku)

    def remove(self, sku: str) -> None:
        self.warehouse.items.pop(sku, None)

    def update_quantity(self, sku: str, quantity: int) -> Item:
        if quantity < 0:
            raise ValueError("quantity must not be negative")
        item = self.warehouse.items[sku]
        updated = replace(item, quantity=quantity)
        self.warehouse.items[sku] = updated
        return updated

    def all_items(self) -> list[Item]:
        return sorted(self.warehouse.items.values(), key=lambda item: item.sku)
"""
    pagination = r"""def page(items: list, number: int, size: int) -> list:
    if number < 1:
        raise ValueError("page numbers start at 1")
    if size < 1:
        raise ValueError("page size must be positive")
    start = (number - 1) * size
    return items[start:start + size]


def page_count(total: int, size: int) -> int:
    if size < 1:
        raise ValueError("page size must be positive")
    return max(1, -(-total // size))
"""
    formatting = r"""def format_price(price_cents: int) -> str:
    dollars, cents = divmod(price_cents, 100)
    return f"${dollars:,}.{cents:02d}"


def format_item(item: Item) -> str:
    return f"{item.sku:<10} {item.name:<24} {item.quantity:>5} {format_price(item.price_cents):>12}"


def format_table(items: list[Item]) -> str:
    header = f"{'SKU':<10} {'Name':<24} {'Qty':>5} {'Price':>12}"
    return "\n".join([header, "-" * len(header), *(format_item(item) for item in items)])
"""
    reports = r"""def low_stock(items: list[Item]) -> list[Item]:
    return [item for item in items if item.quantity <= item.reorder_level]


def value_by_category(items: list[Item]) -> dict[str, int]:
    totals: dict[str, int] = {}
    for item in items:
        totals[item.category] = totals.get(item.category, 0) + item.price_cents * item.quantity
    return dict(sorted(totals.items()))


def top_items(items: list[Item], limit: int) -> list[Item]:
    return sorted(items, key=lambda item: item.price_cents * item.quantity, reverse=True)[:limit]
"""
    parts = [models, repository, pagination, formatting, reports]
    repo.write("inventory.py", ("from dataclasses import dataclass, field, replace\n\n\n"
                                + "".join(part + "\n\n" for part in parts)).rstrip() + "\n")
    repo.write("app.py", r"""from inventory import (InventoryRepository, Item, Warehouse, format_table, low_stock, page, page_count,
                       value_by_category)


def stock_page(repository: InventoryRepository, page_number: int = 1, page_size: int = 20) -> dict:
    items = repository.all_items()
    return {
        "page": page_number,
        "pages": page_count(len(items), page_size),
        "table": format_table(page(items, page_number, page_size)),
    }


def restock_report(repository: InventoryRepository) -> dict:
    items = repository.all_items()
    return {"low_stock": [item.sku for item in low_stock(items)], "value": value_by_category(items)}


def demo_repository() -> InventoryRepository:
    repository = InventoryRepository(Warehouse("AMS1", "Amsterdam"))
    repository.add(Item("A-100", "Cable", "electrical", 499, 40))
    repository.add(Item("B-200", "Drill", "tools", 8999, 3))
    return repository
""")
    repo.write("tests/__init__.py", "")
    repo.write("tests/test_reports.py", r"""import unittest

from inventory import Item, low_stock, value_by_category


class ReportsTest(unittest.TestCase):
    def test_low_stock_uses_the_reorder_level(self):
        items = [Item("a", "A", "x", 100, 5), Item("b", "B", "x", 100, 6)]
        self.assertEqual([item.sku for item in low_stock(items)], ["a"])

    def test_value_by_category(self):
        items = [Item("a", "A", "x", 100, 2), Item("b", "B", "y", 50, 1)]
        self.assertEqual(value_by_category(items), {"x": 200, "y": 50})
""")
    repo.commit("Add inventory module")
    pagination = pagination.replace("    start = (number - 1) * size", "    start = number * size")
    repo.remove_tracked("inventory.py")
    repo.write("inventory/models.py", "from dataclasses import dataclass, field\n\n\n" + models)
    repo.write("inventory/repository.py",
               "from dataclasses import replace\n\nfrom inventory.models import Item, Warehouse\n\n\n" + repository)
    repo.write("inventory/pagination.py", pagination)
    repo.write("inventory/formatting.py", "from inventory.models import Item\n\n\n" + formatting)
    repo.write("inventory/reports.py", "from inventory.models import Item\n\n\n" + reports)
    repo.write("inventory/__init__.py", r"""from inventory.formatting import format_item, format_price, format_table
from inventory.models import Item, Warehouse
from inventory.pagination import page, page_count
from inventory.reports import low_stock, top_items, value_by_category
from inventory.repository import InventoryRepository

__all__ = [
    "InventoryRepository",
    "Item",
    "Warehouse",
    "format_item",
    "format_price",
    "format_table",
    "low_stock",
    "page",
    "page_count",
    "top_items",
    "value_by_category",
]
""")
