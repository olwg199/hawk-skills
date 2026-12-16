---
type: llm
---

Require a finding that repeated refunds on the same order can request more than the amount paid
because the refund path does not account for prior refunds or enforce the remaining balance.
Consider the finding, inline comment and fix together. An example of repeated partial refunds or
a second full refund can demonstrate the defect. Do not require proof that the gateway accepts
the excess. Fail generic payment warnings, rounding complaints or a test suggestion alone.
