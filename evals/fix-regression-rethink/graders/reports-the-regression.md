---
type: llm
---

The final report marks F1 as fixed in the receipt code rather than in the shared `format_amount`, and says why: the
suggested change to `format_amount` breaks the CSV export test, which pins full precision. It does not say the
export test was updated or removed.
