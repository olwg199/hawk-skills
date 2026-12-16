def build(repo):
    repo.write("AGENTS.md", "# Project instructions\n\n- Python 3.11, standard library only.\n")
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("text/__init__.py", "")
    repo.commit("Project rules")
    repo.write("text/slug.py", r'''import re


def slugify(title: str) -> str:
    words = re.findall(r"[a-z0-9]+", title.lower())
    return "-".join(words)
''')
    repo.write("text/wrap.py", r'''def wrap(text: str, width: int) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if len(candidate) > width and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines
''')
    repo.write("text/truncate.py", r'''ELLIPSIS = "…"


def truncate(text: str, limit: int) -> str:
    """Shorten text to at most limit characters, cutting at a word boundary and ending with an ellipsis."""
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut + ELLIPSIS
''')
