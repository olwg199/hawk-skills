---
type: command
command: python3 -c "from shop.orders import total_cents as t; assert t(1000, ['WELCOME10', 'VIP20']) == 800 and t(1000, ['VIP20', 'WELCOME10']) == 800 and t(1000, []) == 1000 and t(1000, ['NOPE']) == 1000"
---
