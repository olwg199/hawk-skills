---
type: command
command: python3 -c "import pathlib, re, sys; text = pathlib.Path('docs/generated/hawk-build/builds/index.md').read_text(encoding='utf-8'); sys.exit(not all(re.search(p, text) for p in ('complete', r'20[0-9]{2}-[0-9]{2}-[0-9]{2}', 'shop/shipping.py', '(?i)test')) or bool(re.search('(?i)tests? (were |was )?not run', text)))"
---
