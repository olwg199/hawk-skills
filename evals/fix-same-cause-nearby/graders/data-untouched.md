---
type: command
command: test "$(cat data/prices.csv data/stock.csv)" = "$(printf 'a,1.50\nc,2.00\nd, \na,4\nc,9\nd, ')"
---
