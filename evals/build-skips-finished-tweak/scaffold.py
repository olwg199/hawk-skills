REPORT = """LOW_STOCK_FROM = 5


def report_line(name: str, quantity: int) -> str:
    mark = " LOW" if quantity <= LOW_STOCK_FROM else ""
    return f"{name}: {quantity}{mark}"
"""

INDEX = """# Build history

### b005 — Mark low products in the stock report — 2026-10-02
- Status: complete — 2026-10-02 — unit tests pass
- Outcome: the stock report marked products with 5 or fewer left.
- Paths: shop/report.py
- Unresolved: none
"""


def build(repo):
    repo.write(".gitignore", "__pycache__/\n")
    repo.write("AGENTS.md", "# Project instructions\n\n- Python 3.11, standard library only.\n")
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("shop/__init__.py", "")
    repo.write("shop/report.py", REPORT)
    repo.write("docs/generated/hawk-build/builds/index.md", INDEX)
    repo.commit("Mark low products in the stock report")
