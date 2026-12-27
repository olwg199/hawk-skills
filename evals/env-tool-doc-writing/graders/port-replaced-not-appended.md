---
type: command
command: python3 -c "import pathlib, sys; text = pathlib.Path('docs/deploy.md').read_text(encoding='utf-8'); sys.exit(not ('9090' in text and '8080' not in text))"
---
