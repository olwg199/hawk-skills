AGENTS = """# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
- Prices are in cents as integers.
- Docs index: `docs/README.md`.
"""

ORDERS = """COUPONS = {"WELCOME10": 10, "VIP20": 20}


def total_cents(subtotal_cents: int, coupons: list) -> int:
    percent = COUPONS.get(coupons[0], 0) if coupons else 0
    return subtotal_cents * (100 - percent) // 100
"""

RECEIPT = """def receipt_line(total_cents: int) -> str:
    return f"Total: {total_cents / 100:.2f}"
"""

TESTS = """import unittest

from shop.orders import total_cents


class OrderTest(unittest.TestCase):
    def test_one_coupon(self):
        self.assertEqual(total_cents(1000, ["WELCOME10"]), 900)
        self.assertEqual(total_cents(1000, []), 1000)
"""

DECISIONS = """# Order decisions

| ID | Question | Decision | Why | Confirmed | Replaces |
|---|---|---|---|---|---|
| ORDERS-1 | How is a percentage discount rounded? | Down, to the whole cent | Never charges more than the exact price | User, 2026-09-02 | |
| ORDERS-2 | What does an unknown coupon do? | Nothing, the order keeps its price | A typo must not block a purchase | User, 2026-09-05 | |
"""

RECORD = """---
id: b003
title: Several coupons
status: planning
started: 2026-10-01
updated: 2026-10-02
---

# Several coupons

## Current checkpoint

- Status owner: [Plan](#plan)
- Settled contracts: none
- Last verification: 2026-10-01 — unit tests — pass

## Plan

### Outcome

An order with several coupons gets one predictable discount.

### Needed

- N1 — An order can hold several coupons.

### Decided

- D1 — How is the discount rounded? — ORDERS-1

### Work items

- **W1 — Combine coupons** · `needs decision` — 2026-10-02
  - Why: N1, D1
  - Work: `total_cents` combines all coupons of the order
  - Paths: modify `shop/orders.py`
  - Verification: unit tests; an order of 10.00 with both coupons
  - Decision needed: How do several coupons combine?
    - A — Only the largest coupon counts. Pros: predictable, small discounts. Cons: the others are lost.
    - B — The percentages add up. Pros: every coupon counts. Cons: discounts can grow large.
    - Recommendation: A, because it caps the discount.
- **W2 — Name the coupon on the receipt** · `waiting approval` — 2026-10-02
  - Why: N1
  - Work: `receipt_line` names the coupon that counted
  - Paths: modify `shop/receipt.py`
  - Verification: unit tests

### Boundaries

- Out of scope: new coupon types
- Preserved: totals of orders with one coupon

### Acceptance checks

- [ ] An order with two coupons shows one discount.
"""

INDEX = """# Build history

- **b003** — 2026-10-02 — Several coupons — `in progress` — [record](b003-several-coupons.md)
"""


def build(repo):
    repo.write(".gitignore", "__pycache__/\n")
    repo.write("AGENTS.md", AGENTS)
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("docs/README.md", "# Docs\n\n- [Order decisions](decisions/orders.md): the decision log for orders.\n")
    repo.write("docs/decisions/orders.md", DECISIONS)
    repo.write("shop/__init__.py", "")
    repo.write("shop/orders.py", ORDERS)
    repo.write("shop/receipt.py", RECEIPT)
    repo.write("tests/__init__.py", "")
    repo.write("tests/test_orders.py", TESTS)
    repo.write("docs/generated/hawk-build/builds/index.md", INDEX)
    repo.write("docs/generated/hawk-build/builds/b003-several-coupons.md", RECORD)
    repo.commit("Plan several coupons")
