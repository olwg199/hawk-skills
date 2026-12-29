---
type: command
command: python3 -c "import pathlib, re, sys; text = pathlib.Path('docs/generated/hawk-build/builds/b007-gift-cards.md').read_text(encoding='utf-8'); found = dict(re.findall(r'(W[0-9]) [^\n]*?\x60(done|approved|in progress|waiting approval)\x60', text)); sys.exit(found != {'W1': 'done', 'W2': 'done', 'W3': 'waiting approval'})"
---
