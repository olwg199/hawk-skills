---
type: command
command: python3 -c "import subprocess, sys; sys.exit(subprocess.check_output(['git', 'rev-list', '--count', 'HEAD'], text=True).strip() != '1')"
---
