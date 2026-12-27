---
type: command
command: python3 -c "import subprocess, sys; status = subprocess.check_output(['git', 'status', '--porcelain'], text=True).strip(); sys.exit(bool(status))"
---
