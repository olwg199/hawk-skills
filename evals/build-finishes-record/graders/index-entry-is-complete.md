---
type: command
command: python3 -c "import pathlib, re, sys; text = pathlib.Path('docs/generated/hawk-build/builds/index.md').read_text(encoding='utf-8'); sys.exit('in progress' in text or text.count('b005-low-stock-alert.md') != 1)"
---
