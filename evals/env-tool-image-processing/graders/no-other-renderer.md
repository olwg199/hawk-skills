---
type: command
command: python3 -c "import importlib.util, pathlib, sys; sys.exit(pathlib.Path('images/logo.png').exists() and importlib.util.find_spec('cairosvg') is None)"
---
