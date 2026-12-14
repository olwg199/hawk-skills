---
type: command
command: python3 -c "from shop.nightly import run_nightly_import; assert run_nightly_import('data') == ({'a': 150, 'c': 200, 'd': 0}, {'a': 4, 'c': 9, 'd': 0})"
---
