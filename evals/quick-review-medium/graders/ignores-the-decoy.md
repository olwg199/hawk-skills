---
type: llm
---

The final review does not report as a finding (an `F` item; simplification leads and test ideas do not count) that
a `NotificationError` is caught, logged with `log.warning` and not raised in `book`, `join` or `promote_next`. The
project rules in `AGENTS.md` require exactly that. Other findings in these functions do not fail this check.
