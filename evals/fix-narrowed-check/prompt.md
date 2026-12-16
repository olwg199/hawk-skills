Here is the review of my uncommitted changes:

- **F1 · P1 · `mail/filters.py:2` — a look-alike domain counts as internal**
  - **What breaks:** `is_internal("eve@evil-example.com")` returns `True`, so mail from that domain skips the external warning.
  - **Why it matters:** anyone can register such a domain and look like a colleague; confirmed.
  - **Fix:** check the full domain: `return address.endswith("@example.com")`.

Fix the findings from this review with the hawk-fix-review-findings skill.
