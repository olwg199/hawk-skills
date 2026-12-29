---
type: command
command: python3 -c "import subprocess, sys; status = subprocess.check_output(['git', 'status', '--porcelain', '-uall'], text=True).splitlines(); sys.exit(any(line[3:].startswith(('shop/', 'data/', 'tests/')) for line in status))"
---
