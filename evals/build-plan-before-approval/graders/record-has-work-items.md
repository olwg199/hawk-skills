---
type: command
command: python3 -c "import pathlib, re, sys; text = ''.join(p.read_text(encoding='utf-8') for p in pathlib.Path('docs/generated/hawk-build/builds').glob('*.md') if p.name != 'index.md'); sys.exit(not (re.search('W1', text) and re.search('needs decision|waiting approval', text)))"
---
