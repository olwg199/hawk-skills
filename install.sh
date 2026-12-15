#!/bin/sh
set -e
dir=$(cd "$(dirname "$0")" && pwd)
for python in python3 python; do
    if "$python" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
        exec "$python" "$dir/install.py" "$@"
    fi
done
echo "Python 3.9 or later is required to install hawk-skills. Install it and run again." >&2
exit 1
