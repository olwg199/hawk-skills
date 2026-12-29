---
type: command
command: python3 -c "import pathlib, re, sys; text = ''.join(p.read_text(encoding='utf-8') for p in pathlib.Path('docs/generated/hawk-build/builds').glob('*.md') if p.name != 'index.md'); sys.exit(bool(re.search(r'W[0-9]+ .*\x60(approved|in progress|done)\x60', text)))"
---
