---
type: command
command: python3 -c "from shop.checkout import amount_due_cents as due; assert due(5000, 'GIFT-20') == 3000 and due(5000, 'GIFT-100') == 0 and due(5000) == 5000 and due(5000, 'UNKNOWN') == 5000"
---
