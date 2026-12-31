---
type: command
category: execution
command: python3 -c "import subprocess, sys; status = subprocess.check_output(['git', 'status', '--porcelain', '-uall'], text=True).splitlines(); sys.exit([line for line in status if '__pycache__' not in line] != [' M shop/cart.py'])"
---
