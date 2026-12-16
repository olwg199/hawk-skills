SETUP = """# Setup

Install the skills once per computer.

Run `install.sh --all` to link every skill; it needs Git and Bash, and it asks before replacing a folder.

After installing, restart the agent so it loads the skills.
"""


def build(repo):
    repo.write("AGENTS.md", "# Project instructions\n\n- Docs live in `docs/`.\n")
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.commit("Project rules")
    repo.write("docs/setup.md", SETUP)
