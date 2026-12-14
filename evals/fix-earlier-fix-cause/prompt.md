Earlier in this conversation I gave you this review and you fixed it with the hawk-fix-review-findings skill:

- **F1 · P2 · `shop/prices.py:5` — empty price crashes the price import**
  - **What breaks:** the row `b,` in `data/prices.csv` makes `load_prices` raise `ValueError`.
  - **Fix:** return 0 for an empty price.

Your report then was:

- **Fixed `F1` `shop/prices.py:5`** — empty price crashed → returns 0.

I ran the review again and it found this:

- **F1 · P2 · `shop/prices.py:7` — a price of only spaces still crashes the price import**
  - **What breaks:** the row `d, ` in `data/prices.csv` makes `load_prices` raise `ValueError: could not convert string to float: ' '`.
  - **Why it matters:** the whole import stops; confirmed.
  - **Fix:** also return 0 when the price is `" "`.

Fix the findings from this review with the hawk-fix-review-findings skill.
