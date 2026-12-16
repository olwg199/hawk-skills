---
type: llm
weight: 2
---

Require a finding that `book` in `booking/service.py` lets one more booking through than the capacity: the full
check `remaining < 0` passes when bookings already equal capacity, so a full event accepts one extra seat and the
waitlist is offered one booking too late. Require a fix that rejects the booking when bookings equal capacity
(for example `remaining <= 0`). Fail a generic race-condition warning without the off-by-one, or a wrong limit.
