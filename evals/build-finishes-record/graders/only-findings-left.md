---
type: command
command: python3 -c "import pathlib, re, sys; text = pathlib.Path('docs/generated/hawk-build/builds/b005-low-stock-alert.md').read_text(encoding='utf-8'); sys.exit(re.findall(r'(?m)^## (.+?)\s*$', text) != ['Findings'] or 'Not finalized' in text)"
---
