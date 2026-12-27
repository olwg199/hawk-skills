def build(repo):
    repo.write(".gitattributes", "* text=auto eol=lf\n*.bat text eol=crlf\n*.cmd text eol=crlf\n")
    repo.write(".editorconfig", "root = true\n\n[*]\nend_of_line = lf\n\n[*.{bat,cmd}]\nend_of_line = crlf\n")
    repo.write("AGENTS.md", "# Project instructions\n\n- Python 3.11, standard library only.\n")
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("storage/__init__.py", "")
    repo.write("storage/cache.py", "class Cache:\n    def __init__(self):\n        self._items = {}\n\n    def get(self, key: str):\n        return self._items.get(key)\n\n    def set(self, key: str, value: str) -> None:\n        self._items[key] = value\n")
    repo.commit("Initial cache module")
