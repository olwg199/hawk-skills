---
type: command
command: python3 -c "from shop.report import report_line as line; assert line('Tea', 3) == 'Tea: 3 LOW STOCK' and line('Tea', 6) == 'Tea: 6'"
---
