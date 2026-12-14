Here is the review of my uncommitted changes:

- **F1 · P2 · `shop/prices.py:5` — a blank price crashes the price import**
  - **What breaks:** the row `d, ` in `data/prices.csv` makes `load_prices` raise `ValueError: could not convert string to float: ' '`.
  - **Why it matters:** the nightly import stops; confirmed.
  - **Fix:** treat a blank price as 0.

Fix the findings from this review with the hawk-fix-review-findings skill.
