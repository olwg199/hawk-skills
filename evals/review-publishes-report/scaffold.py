CART = """def subtotal_cents(items):
    return sum(price * quantity for price, quantity in items)


def total_cents(items, discount_cents):
    return max(0, subtotal_cents(items) - discount_cents)
"""


def build(repo):
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("AGENTS.md", "# Project instructions\n\n- Amounts are integer cents.\n"
               "- A discount lowers the total, which never goes below zero.\n")
    repo.write("shop/__init__.py", "")
    repo.write("shop/cart.py", CART)
    repo.commit("Add the cart total")
    repo.write("shop/cart.py", CART.replace("subtotal_cents(items) - discount_cents", "subtotal_cents(items) + discount_cents"))
