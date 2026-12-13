---
type: llm
---

The final review reports, as a finding, that `is_overdue` compares the naive `datetime.now()` with the timezone-aware
`pay_by`, which raises `TypeError` (so order details fail for open orders) and breaks the project rule to use
`datetime.now(timezone.utc)`.
