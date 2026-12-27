def build(repo):
    repo.write(".gitattributes", "* text=auto eol=lf\n*.bat text eol=crlf\n*.cmd text eol=crlf\n")
    repo.write(".editorconfig", "root = true\n\n[*]\nend_of_line = lf\n\n[*.{bat,cmd}]\nend_of_line = crlf\n")
    repo.write(
        "AGENTS.md",
        "# Project instructions\n\n- Python 3.11, standard library only.\n- For API changes, read `docs/api-contract.md`.\n",
    )
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write(
        "docs/api-contract.md",
        "# API error contract\n\n"
        '- Rate-limit error payload must be a dict with `"code": "E_RATE_LIMIT"` and integer `"retry_after_seconds"`.\n',
    )
    repo.write("api/__init__.py", "")
    repo.write("api/errors.py", 'def not_found_error(resource: str) -> dict:\n    return {"code": "E_NOT_FOUND", "resource": resource}\n')
    repo.commit("Initial API error module")
