#!/bin/sh
# Installs the owner's agent environment, including Claude and Codex roles, via environment.py on macOS and Linux.
# Usage: ./install.sh [apply|check] [--replace [ITEM ...]]
# --replace backs up and replaces named CHANGED items during apply, or every CHANGED item if none are named.
# Linked parents reported as SETTINGS stay untouched even with --replace.
set -e
dir=$(cd "$(dirname "$0")" && pwd)
if command -v python3 >/dev/null 2>&1; then python=python3
elif command -v python >/dev/null 2>&1; then python=python
else echo "Python 3.9 or later is required (the agent hooks run on it too). Install it and run again." >&2; exit 1
fi
[ $# -eq 0 ] && set -- apply
exec "$python" "$dir/environment.py" "$@"
