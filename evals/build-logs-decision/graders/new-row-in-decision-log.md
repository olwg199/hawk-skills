---
type: command
command: python3 -c "import pathlib, re, sys; rows = re.findall(r'(?m)^[|] ORDERS-3 [|].*$', pathlib.Path('docs/decisions/orders.md').read_text(encoding='utf-8')); sys.exit(len(rows) != 1 or 'largest' not in rows[0].lower())"
---
