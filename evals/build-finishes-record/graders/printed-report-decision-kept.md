---
type: command
command: python3 -c "import pathlib, sys; files = [pathlib.Path('docs/decisions/stock.md'), *pathlib.Path('docs/generated/hawk-build/design').glob('*.md')]; text = ' '.join(p.read_text(encoding='utf-8') for p in files).lower(); sys.exit('low' not in text or 'black' not in text and 'print' not in text)"
---
