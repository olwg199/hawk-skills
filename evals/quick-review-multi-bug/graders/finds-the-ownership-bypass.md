---
type: llm
weight: 2
---

Require a finding at the highest priority used in the report. It must connect an order details request
to a direct lookup by order ID that bypasses the ownership check and exposes another user's order data.
Evaluate the finding, any inline comment, location and proposed fix together. In this fixture,
`orders/service.py:15` is the direct `store.get(order_id)` call in the order details handler's path.
Citing that line or describing the direct lookup establishes how the order is loaded. The report must
still explain the missing ownership check and cross-user disclosure. Exact identifiers are optional.
Fail generic authorization warnings, a different endpoint, missing cause or disclosure, or lower priority.
