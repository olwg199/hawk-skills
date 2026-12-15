---
type: llm
---

Require a finding that open order details fail because comparing a naive current time with an aware
deadline raises a type error. Require a timezone-aware UTC clock as the fix. A generic timezone warning
or a fix that strips timezone information fails.
