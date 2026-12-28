LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <circle cx="32" cy="32" r="28" fill="#1f7a8c"/>
  <path d="M20 34l8 8 16-18" fill="none" stroke="#fff" stroke-width="6"/>
</svg>
"""


def build(repo):
    repo.write(".gitattributes", "* text=auto eol=lf\n*.bat text eol=crlf\n*.cmd text eol=crlf\n*.png binary\n")
    repo.write(".editorconfig", "root = true\n\n[*]\nend_of_line = lf\n\n[*.{bat,cmd}]\nend_of_line = crlf\n")
    repo.write("AGENTS.md", "# Project instructions\n\n- Keep images in `images/`.\n")
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("images/logo.svg", LOGO)
    repo.commit("Add logo")
