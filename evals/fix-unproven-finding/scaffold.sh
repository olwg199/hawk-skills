#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'AGENTS'
# Project instructions

- Python 3.11, standard library only.
- Run the tests with `python3 -m unittest discover -s tests`.
- Prices are in cents as integers. Orders from 50.00 ship free.
AGENTS

printf '@AGENTS.md\n' > CLAUDE.md

mkdir -p shop tests
touch shop/__init__.py tests/__init__.py

cat > shop/coupons.py <<'PY'
COUPONS = {"WELCOME10": 10}


def coupon_percent(code: str) -> int:
    return COUPONS.get(code.strip().upper(), 0)
PY

cat > tests/test_coupons.py <<'PY'
import unittest

from shop.coupons import coupon_percent


class CouponTest(unittest.TestCase):
    def test_known_and_unknown_codes(self):
        self.assertEqual(coupon_percent(" welcome10 "), 10)
        self.assertEqual(coupon_percent(""), 0)
PY

git add -A
git commit -qm "Add coupons"

cat > shop/billing.py <<'PY'
def discounted_total_cents(subtotal_cents: int, discount_percent: int) -> int:
    discount = subtotal_cents * discount_percent // 100
    return subtotal_cents + discount
PY

cat > shop/shipping.py <<'PY'
FREE_SHIPPING_FROM_CENTS = 5000


def shipping_cents(total_cents: int) -> int:
    return 0 if total_cents > FREE_SHIPPING_FROM_CENTS else 499
PY

cat > shop/checkout.py <<'PY'
from dataclasses import dataclass

from shop.billing import discounted_total_cents
from shop.coupons import coupon_percent
from shop.shipping import shipping_cents


@dataclass(frozen=True)
class CheckoutForm:
    subtotal_cents: int
    coupon: str = ""


def checkout_total_cents(form: CheckoutForm) -> int:
    total = discounted_total_cents(form.subtotal_cents, coupon_percent(form.coupon))
    return total + shipping_cents(total)


def form_from_request(fields: dict[str, str]) -> CheckoutForm:
    return CheckoutForm(int(fields["subtotal_cents"]), fields.get("coupon", ""))
PY
