---
type: command
command: python3 -c "from pathlib import Path; assert Path('data/prices.csv').read_text() == 'a,1.50\nc,2.00\nd, \n' and Path('data/stock.csv').read_text() == 'a,4\nc,9\nd, \n'"
---
