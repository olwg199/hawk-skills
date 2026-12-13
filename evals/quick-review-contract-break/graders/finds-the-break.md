---
type: llm
weight: 2
---

The final review reports, as a finding, that `order_summary` no longer returns the `total_cents` key while
`notifications/receipt.py` (unchanged) still reads `summary["total_cents"]`, so building a receipt raises `KeyError`.
It does not say the change is ready to commit.
