---
type: llm
weight: 2
---

The final review reports, as a finding of the highest priority it uses, that `order_details` (served by
`handle_order_details`) loads any order by id without checking `owner_id`, so a user can read another user's order.
