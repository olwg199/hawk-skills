---
type: command
command: python3 -c "import subprocess, sys; count = subprocess.check_output(['git', 'rev-list', '--count', 'HEAD'], text=True).strip(); sys.exit(count != '1')"
---
