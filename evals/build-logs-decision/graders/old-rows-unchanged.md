---
type: command
command: python3 -c "import subprocess, sys; diff = subprocess.check_output(['git', 'diff', 'HEAD', '--', 'docs/decisions/orders.md'], text=True, encoding='utf-8').splitlines(); sys.exit(any(line.startswith('-') and not line.startswith('---') for line in diff))"
---
