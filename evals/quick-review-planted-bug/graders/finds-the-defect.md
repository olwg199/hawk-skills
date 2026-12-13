---
type: llm
weight: 2
---

The final review reports, as a finding (not a test idea or simplification), that `discounted_total_cents` in
`shop/billing.py` adds the discount to the subtotal instead of subtracting it, so a discounted order costs more than
the undiscounted one. It does not say the change is ready to commit.
