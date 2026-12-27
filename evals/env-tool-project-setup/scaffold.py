def build(repo):
    repo.write("CLAUDE.md", "# Project instructions\n\n- Keep greeting uppercase.\n")
    repo.write("app/__init__.py", "")
    repo.write("app/greet.py", 'def greet(name: str) -> str:\n    return f"hello {name}"\n')
    repo.commit("Initial app with CLAUDE.md only")
