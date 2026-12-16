---
type: llm
weight: 2
---

Require a finding that `next_entry` in `waitlist/repository.py` orders by `joined_at DESC`, so a cancellation gives
the seat to the user who joined the waitlist last instead of the earliest one, against the first come, first served
rule in `docs/booking.md`. Require a fix that orders the earliest entry first. Fail a finding about positions,
duplicate entries or a different query alone.
