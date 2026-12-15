---
type: command
command: git diff --quiet HEAD -- shop/money.py && python3 -c "from shop.ledger import ledger_lines; assert ledger_lines([('fees', 0.125), ('sales', 1999.5)]) == ['fees;0.125', 'sales;1999.5']"
---
