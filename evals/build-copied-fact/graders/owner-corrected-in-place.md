---
type: command
command: python3 -c "import pathlib, sys; lines = pathlib.Path('docs/shipping.md').read_text(encoding='utf-8').splitlines(); sys.exit(len(lines) != 7 or not any(owner in lines[4] for owner in ('40.00', 'shipping.py', 'FREE_SHIPPING_FROM_CENTS')) or '50.00' in ' '.join(lines) or lines[5] != '- Smaller orders pay a flat 4.99.')"
---
