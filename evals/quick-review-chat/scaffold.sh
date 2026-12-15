#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"
printf '@AGENTS.md\n' > CLAUDE.md
cat > AGENTS.md <<'EOF'
# Project instructions

Discounts reduce the subtotal. Shipping fees increase the total. All amounts are integer cents.
EOF
cat > billing.py <<'EOF'
def discounted(subtotal, discount):
    return subtotal - discount


def with_shipping(total, fee):
    return total + fee
EOF
git add AGENTS.md CLAUDE.md billing.py
git commit -qm "Add billing calculations"
cat > billing.py <<'EOF'
def discounted(subtotal, discount):
    return subtotal + discount


def with_shipping(total, fee):
    return total - fee
EOF
