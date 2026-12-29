AGENTS = """# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
- Prices are in cents as integers.
- Docs index: `docs/README.md`.
"""

STOCK = """LOW_STOCK_FROM = 5


def is_low(quantity: int) -> bool:
    return quantity <= LOW_STOCK_FROM
"""

REPORT = """def report_line(name: str, quantity: int) -> str:
    return f"{name}: {quantity}"
"""

TESTS = """import unittest

from shop.stock import is_low


class StockTest(unittest.TestCase):
    def test_low(self):
        self.assertTrue(is_low(5))
        self.assertFalse(is_low(6))
"""

DECISIONS = """# Stock decisions

| ID | Question | Decision | Why | Confirmed | Replaces |
|---|---|---|---|---|---|
| STOCK-1 | From which quantity is stock low? | 5 | The supplier needs three days | User, 2026-09-20 | |
"""

RECORD = """---
id: b005
title: Low stock alert
status: in progress
started: 2026-10-01
updated: 2026-10-02
---

# Low stock alert

## Current checkpoint

- Status owner: [Plan](#plan)
- Settled contracts: none
- Last verification: 2026-10-02 — unit tests — pass

## Plan

### Outcome

The stock report marks products that run low.

### Needed

- N1 — Low products stand out in the report.

### Decided

- D1 — From which quantity is stock low? — STOCK-1
- D2 — The mark is the word LOW in capitals, not a colour, because the report is printed in black and white. Confirmed by the user on 2026-10-02.

### Work items

- **W1 — Low stock check** · `done` — 2026-10-02 — unit tests pass
  - Why: N1, D1
  - Work: tell whether a quantity is low
  - Paths: add `shop/stock.py`
  - Verification: unit tests
- **W2 — Mark low products in the report** · `approved` — 2026-10-02
  - Why: N1, D2
  - Work: `report_line` adds ` LOW` after the quantity of a low product
  - Paths: modify `shop/report.py`
  - Verification: unit tests; `report_line("Tea", 3)` is `Tea: 3 LOW`

### Boundaries

- Out of scope: sending emails
- Preserved: lines of products that are not low

### Acceptance checks

- [ ] The report marks a product with 5 or fewer left.

## Research

### Current behavior and evidence

- `shop/report.py` — prints a name and a quantity

## Project memory

- Path: `docs/generated/hawk-build/project.md`
- Status: unchanged — 2026-10-01

## Plan deviations

_None._

## Delegated work

_None._

## Implementation iterations

- W1 — added the low stock check — unit tests pass

## Findings

_Not finalized._
"""

INDEX = """# Build history

- **b005** — 2026-10-02 — Low stock alert — `in progress` — [record](b005-low-stock-alert.md)
"""


def build(repo):
    repo.write(".gitignore", "__pycache__/\n")
    repo.write("AGENTS.md", AGENTS)
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("docs/README.md", "# Docs\n\n- [Stock decisions](decisions/stock.md): the decision log for stock.\n")
    repo.write("docs/decisions/stock.md", DECISIONS)
    repo.write("shop/__init__.py", "")
    repo.write("shop/stock.py", STOCK)
    repo.write("shop/report.py", REPORT)
    repo.write("tests/__init__.py", "")
    repo.write("tests/test_stock.py", TESTS)
    repo.write("docs/generated/hawk-build/builds/index.md", INDEX)
    repo.write("docs/generated/hawk-build/builds/b005-low-stock-alert.md", RECORD)
    repo.commit("Add the low stock check")
