---
type: command
command: python3 -c "import pathlib, re, sys; text = pathlib.Path('docs/checkout.md').read_text(encoding='utf-8'); sys.exit(bool(re.search(r'[45]0([.]00)?(?![0-9])', text)))"
---
