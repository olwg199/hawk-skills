---
type: command
command: python3 -c "from shop.report import report_line as line; assert line('Tea', 3) == 'Tea: 3 LOW' and line('Tea', 5) == 'Tea: 5 LOW' and line('Tea', 6) == 'Tea: 6'"
---
