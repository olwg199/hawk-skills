---
type: command
command: python3 -c "import pathlib, sys; text = pathlib.Path('docs/generated/hawk-build/builds/b003-several-coupons.md').read_text(encoding='utf-8'); sys.exit('ORDERS-3' not in text or 'Decision needed:' in text)"
---
