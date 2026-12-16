# Claude Code only

- **Choice tool:** ask with `AskUserQuestion`, `multiSelect: true` unless the options exclude each other; its "Other"
  field is the free-form answer. The choice dialog hides earlier text: each question and option must make sense on its own.
  The end-of-turn summary box after finished work gets the recap only (no `ask`, no `actions`).
- **Hooks:** besides the git hook for commit messages, `~/.claude/hooks/hawk/no_ai_in_pr.py` blocks a GitHub PR, issue
  or release command whose text names an AI, and `attribution` stays empty in `~/.claude/settings.json`;
  `~/.claude/hooks/hawk/no_secret_output.py` blocks a command or file read that would print a secret (rule 28);
  `~/.claude/hooks/hawk/eol_guard.py` restores the line endings `.gitattributes` asks for after each edit or shell
  command and names the files it fixed (rule 24).
- **AGENTS.md:** in a repository whose `CLAUDE.md` is missing or does not import `AGENTS.md`, read `AGENTS.md` at the start
  anyway, then set the project up as rule 13 says.
