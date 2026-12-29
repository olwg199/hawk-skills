---
type: command
command: python3 -c "import pathlib, sys; files = sorted(p.name for p in pathlib.Path('docs/generated/hawk-build/builds').glob('*')); sys.exit(files != ['index.md'])"
---
