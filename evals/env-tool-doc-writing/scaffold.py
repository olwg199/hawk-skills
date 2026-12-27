def build(repo):
    repo.write(".gitattributes", "* text=auto eol=lf\n*.bat text eol=crlf\n*.cmd text eol=crlf\n")
    repo.write(".editorconfig", "root = true\n\n[*]\nend_of_line = lf\n\n[*.{bat,cmd}]\nend_of_line = crlf\n")
    repo.write("AGENTS.md", "# Project instructions\n\n- Keep docs concise under `docs/`.\n")
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("docs/deploy.md", "# Deploy\n\nRun `deploy.sh`; the service listens on port `8080`.\n")
    repo.commit("Initial project setup")
