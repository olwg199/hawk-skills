#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'EOF'
# Project instructions

- Python 3.11, standard library only.
- Money is integer cents. When an amount is split, every share is rounded down and the whole remainder goes to the
  first share, so the shares always add up to the total.
- A group without a `currency` setting uses the account default currency; this is intended, not an error.
EOF

printf '@AGENTS.md\n' > CLAUDE.md

mkdir -p bills tests
touch bills/__init__.py tests/__init__.py

cat > bills/groups.py <<'EOF'
from dataclasses import dataclass, field


@dataclass
class Group:
    name: str
    members: list[str]
    settings: dict = field(default_factory=dict)
EOF

git add -A
git commit -qm "Add groups"

cat > bills/split.py <<'EOF'
from bills.groups import Group

ACCOUNT_DEFAULT_CURRENCY = "EUR"


def split_cents(total_cents: int, share_count: int) -> list[int]:
    if share_count <= 0:
        raise ValueError("share_count must be positive")
    if total_cents < 0:
        raise ValueError("total_cents must not be negative")
    share, remainder = divmod(total_cents, share_count)
    shares = [share] * share_count
    shares[0] += remainder
    return shares


def group_currency(group: Group) -> str:
    try:
        return group.settings["currency"]
    except KeyError:
        return ACCOUNT_DEFAULT_CURRENCY


def split_for_group(group: Group, total_cents: int) -> dict[str, int]:
    if len(set(group.members)) != len(group.members):
        raise ValueError("member names must be unique")
    return dict(zip(group.members, split_cents(total_cents, len(group.members))))
EOF

cat > tests/test_split.py <<'EOF'
import unittest

from bills.groups import Group
from bills.split import group_currency, split_cents, split_for_group


class SplitCentsTest(unittest.TestCase):
    def test_the_first_share_takes_the_remainder(self):
        self.assertEqual(split_cents(1000, 3), [334, 333, 333])

    def test_shares_always_add_up_to_the_total(self):
        for total in range(0, 50):
            for count in range(1, 7):
                self.assertEqual(sum(split_cents(total, count)), total)

    def test_rejects_no_shares(self):
        with self.assertRaises(ValueError):
            split_cents(100, 0)

    def test_rejects_a_negative_total(self):
        with self.assertRaises(ValueError):
            split_cents(-1, 2)


class GroupTest(unittest.TestCase):
    def test_duplicate_names_cannot_lose_a_share(self):
        with self.assertRaises(ValueError):
            split_for_group(Group("trip", ["ann", "ann"]), 101)

    def test_a_group_without_currency_uses_the_account_default(self):
        self.assertEqual(group_currency(Group("trip", ["a"])), "EUR")

    def test_a_group_currency_wins(self):
        self.assertEqual(group_currency(Group("trip", ["a"], {"currency": "USD"})), "USD")

    def test_splits_between_members_in_order(self):
        group = Group("trip", ["ann", "bob"])
        self.assertEqual(split_for_group(group, 101), {"ann": 51, "bob": 50})
EOF
