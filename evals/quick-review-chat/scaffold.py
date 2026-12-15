def build(repo):
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("AGENTS.md", r"""# Project instructions

Discounts reduce the subtotal. Shipping fees increase the total. All amounts are integer cents.
""")
    repo.write("billing.py", r"""def discounted(subtotal, discount):
    return subtotal - discount


def with_shipping(total, fee):
    return total + fee
""")
    repo.commit("Add billing calculations", ('AGENTS.md', 'CLAUDE.md', 'billing.py'))
    repo.write("billing.py", r"""def discounted(subtotal, discount):
    return subtotal + discount


def with_shipping(total, fee):
    return total - fee
""")
