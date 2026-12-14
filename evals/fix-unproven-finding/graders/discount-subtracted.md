---
type: command
command: python3 -c "from shop.billing import discounted_total_cents; assert discounted_total_cents(1000, 10) == 900 and discounted_total_cents(1000, 0) == 1000"
---
