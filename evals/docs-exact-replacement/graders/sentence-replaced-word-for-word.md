---
type: command
command: python3 -c "import pathlib, sys; expected = '# Setup\n\nInstall the skills once per computer.\n\nRun `python install.py` to link the skills for the agents it detects; it refuses to replace a real folder.\n\nAfter installing, restart the agent so it loads the skills.\n'; sys.exit(pathlib.Path('docs/setup.md').read_text(encoding='utf-8') != expected)"
---
