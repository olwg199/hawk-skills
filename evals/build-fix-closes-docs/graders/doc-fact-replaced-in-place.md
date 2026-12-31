---
type: command
command: python3 -c "import pathlib, sys; lines = pathlib.Path('docs/shipping.md').read_text(encoding='utf-8').splitlines(); sys.exit(len(lines) != 7 or '40.00' not in lines[4] or '50.00' in ' '.join(lines) or lines[5] != '- Smaller orders pay a flat 4.99.')"
---
