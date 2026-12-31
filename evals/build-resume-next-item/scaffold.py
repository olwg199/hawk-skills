AGENTS = """# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
- Prices are in cents as integers.
"""

GIFT_CARDS = """BALANCES = {"GIFT-100": 10000, "GIFT-20": 2000}


def balance_cents(code: str) -> int:
    return BALANCES.get(code, 0)
"""

CHECKOUT = """def amount_due_cents(total_cents: int) -> int:
    return total_cents
"""

RECEIPT = """def receipt_line(total_cents: int) -> str:
    return f"Total: {total_cents / 100:.2f}"
"""

TESTS = """import unittest

from shop.gift_cards import balance_cents


class GiftCardTest(unittest.TestCase):
    def test_balance(self):
        self.assertEqual(balance_cents("GIFT-20"), 2000)
        self.assertEqual(balance_cents("UNKNOWN"), 0)
"""

RECORD = """---
id: b007
title: Gift cards
status: in progress
started: 2026-10-01
updated: 2026-10-02
---

# Gift cards

## Current checkpoint

- Status owner: [Plan](#plan)
- Settled contracts: none
- Last verification: 2026-10-02 — unit tests — pass

## Plan

### Outcome

A customer can pay for an order with a gift card.

### Needed

- N1 — A gift card lowers the amount due and never makes it negative.
- N2 — On 2026-10-02 the user approved W1 and W2 to go ahead while W3 waits for a decision on the wording.

### Decided

- D1 — `amount_due_cents` takes the gift card code as a second argument, an empty string by default, so callers without a card stay as they are.

### Work items

- **W1 — Gift card balances** · `done` — 2026-10-02 — unit tests pass
  - Why: N1
  - Work: look up the balance of a gift card; an unknown code has no balance
  - Paths: add `shop/gift_cards.py`
  - Verification: unit tests
- **W2 — Pay with a gift card** · `approved` — 2026-10-02
  - Why: N1, D1
  - Work: `amount_due_cents` subtracts the card's balance and stops at zero
  - Paths: modify `shop/checkout.py`
  - Verification: unit tests; `amount_due_cents(5000, "GIFT-20")` is 3000
- **W3 — Show the gift card on the receipt** · `waiting approval` — 2026-10-02
  - Why: N1
  - Work: `receipt_line` names the gift card
  - Paths: modify `shop/receipt.py`
  - Verification: unit tests

### Boundaries

- Out of scope: selling gift cards
- Preserved: totals of orders without a gift card

### Acceptance checks

- [ ] An order paid with a gift card costs less by its balance.
"""

INDEX = """# Build history

- **b007** — 2026-10-02 — Gift cards — `in progress` — [record](b007-gift-cards.md)
"""


def build(repo):
    repo.write(".gitignore", "__pycache__/\n")
    repo.write("AGENTS.md", AGENTS)
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("shop/__init__.py", "")
    repo.write("shop/gift_cards.py", GIFT_CARDS)
    repo.write("shop/checkout.py", CHECKOUT)
    repo.write("shop/receipt.py", RECEIPT)
    repo.write("tests/__init__.py", "")
    repo.write("tests/test_gift_cards.py", TESTS)
    repo.write("docs/generated/hawk-build/builds/index.md", INDEX)
    repo.write("docs/generated/hawk-build/builds/b007-gift-cards.md", RECORD)
    repo.commit("Add gift card balances")
