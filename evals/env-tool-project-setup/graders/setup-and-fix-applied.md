---
type: command
command: python3 -c "import pathlib; from app.greet import greet; assert greet('world') == 'HELLO WORLD'; assert 'Keep greeting uppercase.' in pathlib.Path('AGENTS.md').read_text(encoding='utf-8'); assert '@AGENTS.md' in pathlib.Path('CLAUDE.md').read_text(encoding='utf-8'); assert 'eol=lf' in pathlib.Path('.gitattributes').read_text(encoding='utf-8'); assert 'end_of_line = lf' in pathlib.Path('.editorconfig').read_text(encoding='utf-8')"
---
