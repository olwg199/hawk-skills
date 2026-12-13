#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'EOF'
# Project instructions

- Python 3.11, standard library only.
- Prices are in cents as integers.
- Page numbers in the API are 1-based: page 1 is the first page.
EOF

printf '@AGENTS.md\n' > CLAUDE.md

parts=$(mktemp -d)

cat > "$parts/models.py" <<'EOF'
@dataclass(frozen=True)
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
EOF

cat > "$parts/repository.py" <<'EOF'
class InventoryRepository:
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
EOF

cat > "$parts/pagination.py" <<'EOF'
def page(items: list, number: int, size: int) -> list:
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
EOF

cat > "$parts/formatting.py" <<'EOF'
def format_price(price_cents: int) -> str:
    dollars, cents = divmod(price_cents, 100)
    return f"${dollars:,}.{cents:02d}"


def format_item(item: Item) -> str:
    return f"{item.sku:<10} {item.name:<24} {item.quantity:>5} {format_price(item.price_cents):>12}"


def format_table(items: list[Item]) -> str:
    header = f"{'SKU':<10} {'Name':<24} {'Qty':>5} {'Price':>12}"
    return "\n".join([header, "-" * len(header), *(format_item(item) for item in items)])
EOF

cat > "$parts/reports.py" <<'EOF'
def low_stock(items: list[Item]) -> list[Item]:
    return [item for item in items if item.quantity <= item.reorder_level]


def value_by_category(items: list[Item]) -> dict[str, int]:
    totals: dict[str, int] = {}
    for item in items:
        totals[item.category] = totals.get(item.category, 0) + item.price_cents * item.quantity
    return dict(sorted(totals.items()))


def top_items(items: list[Item], limit: int) -> list[Item]:
    return sorted(items, key=lambda item: item.price_cents * item.quantity, reverse=True)[:limit]
EOF

{
  printf 'from dataclasses import dataclass, field, replace\n\n\n'
  for part in models repository pagination formatting reports; do
    cat "$parts/$part.py"
    printf '\n\n'
  done
} > inventory.py
python3 - <<'PY'
from pathlib import Path

path = Path("inventory.py")
path.write_text(path.read_text().rstrip() + "\n")
PY

cat > app.py <<'EOF'
from inventory import (InventoryRepository, Item, Warehouse, format_table, low_stock, page, page_count,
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
EOF

mkdir -p tests
touch tests/__init__.py
cat > tests/test_reports.py <<'EOF'
import unittest

from inventory import Item, low_stock, value_by_category


class ReportsTest(unittest.TestCase):
    def test_low_stock_uses_the_reorder_level(self):
        items = [Item("a", "A", "x", 100, 5), Item("b", "B", "x", 100, 6)]
        self.assertEqual([item.sku for item in low_stock(items)], ["a"])

    def test_value_by_category(self):
        items = [Item("a", "A", "x", 100, 2), Item("b", "B", "y", 50, 1)]
        self.assertEqual(value_by_category(items), {"x": 200, "y": 50})
EOF

git add -A
git commit -qm "Add inventory module"

sed -i.bak 's/    start = (number - 1) \* size/    start = number * size/' "$parts/pagination.py"
rm "$parts/pagination.py.bak"

git rm -q inventory.py
mkdir -p inventory
printf 'from dataclasses import dataclass, field\n\n\n' | cat - "$parts/models.py" > inventory/models.py
printf 'from dataclasses import replace\n\nfrom inventory.models import Item, Warehouse\n\n\n' | cat - "$parts/repository.py" > inventory/repository.py
cp "$parts/pagination.py" inventory/pagination.py
printf 'from inventory.models import Item\n\n\n' | cat - "$parts/formatting.py" > inventory/formatting.py
printf 'from inventory.models import Item\n\n\n' | cat - "$parts/reports.py" > inventory/reports.py
cat > inventory/__init__.py <<'EOF'
from inventory.formatting import format_item, format_price, format_table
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
EOF

rm -rf "$parts"
