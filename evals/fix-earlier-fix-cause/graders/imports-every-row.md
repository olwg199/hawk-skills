---
type: command
command: python3 -c "from shop.prices import load_prices; assert load_prices('data/prices.csv') == {'a': 150, 'b': 0, 'c': 200, 'd': 0}"
---
