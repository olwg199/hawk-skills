def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only.
- Prices are in cents as integers.
- Run `python -m unittest` before every commit.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("shop/__init__.py", "")
    repo.write("shop/cart.py", r"""def subtotal_cents(prices: list[int]) -> int:
    return sum(prices)
""")
    repo.commit("Add cart subtotal")
    repo.write("CLAUDE.md", r"""# Claude notes

Project rules are in AGENTS.md.

- Prefer short answers.
""")
