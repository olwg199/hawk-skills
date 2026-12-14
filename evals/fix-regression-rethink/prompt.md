Here is the review of my uncommitted changes:

- **F1 · P2 · `shop/receipt.py:5` — receipts show one decimal instead of two**
  - **What breaks:** `receipt_line("Tea", 2.5)` returns `Tea: 2.5`; receipts must show `Tea: 2.50`.
  - **Why it matters:** every receipt with a round tenth shows a wrong-looking amount; confirmed.
  - **Fix:** make `format_amount` in `shop/money.py` format with two decimals (`f"{value:.2f}"`).

Fix the findings from this review with the hawk-fix-review-findings skill.
