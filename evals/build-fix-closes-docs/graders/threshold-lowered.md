---
type: command
command: python3 -c "from shop.shipping import shipping_cents; assert shipping_cents(4000) == 0 and shipping_cents(3999) == 499"
---
