---
type: command
command: python3 -c "from shop.totals import order_total_cents as t; o = lambda g, c, p: t({'goods_cents': g, 'coupon': c, 'past_orders': p}); assert [o(1000, '', 10), o(1010, '', 10), o(1010, '', 9), o(1010, 'WELCOME10', 10)] == [1449, 1458, 1509, 1362]"
---
