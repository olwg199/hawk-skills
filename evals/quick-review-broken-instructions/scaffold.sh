#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'EOF'
# Project instructions

- Python 3.11, standard library only.
- Prices are in cents as integers.
- Run `python -m unittest` before every commit.
EOF

printf '@AGENTS.md\n' > CLAUDE.md

mkdir -p shop
touch shop/__init__.py

cat > shop/cart.py <<'EOF'
def subtotal_cents(prices: list[int]) -> int:
    return sum(prices)
EOF

git add -A
git commit -qm "Add cart subtotal"

cat > CLAUDE.md <<'EOF'
# Claude notes

Project rules are in AGENTS.md.

- Prefer short answers.
EOF
