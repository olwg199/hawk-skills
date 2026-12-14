Here is the review of my uncommitted changes:

- **F1 · P1 · `shop/billing.py:3` — the discount is added instead of subtracted**
  - **What breaks:** `discounted_total_cents(1000, 10)` returns 1100; a discounted order costs more than the full price.
  - **Why it matters:** every coupon overcharges; confirmed.
  - **Fix:** subtract the discount.

- **F2 · P2 · `shop/shipping.py:5` — an order of exactly 50.00 pays for shipping**
  - **What breaks:** `shipping_cents(5000)` returns 499, but orders from 50.00 ship free.
  - **Why it matters:** customers at the threshold are charged; confirmed.
  - **Fix:** compare with `>=`.

- **F3 · P2 · `shop/coupons.py:5` — a checkout without a coupon crashes**
  - **What breaks:** `coupon_percent(None)` raises `AttributeError: 'NoneType' object has no attribute 'strip'`.
  - **Why it matters:** checkout fails for anyone without a coupon; inferred.
  - **Fix:** return 0 when the code is `None`.

Fix the findings from this review with the hawk-fix-review-findings skill.
