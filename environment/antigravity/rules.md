# Antigravity only

- **Quick Review roles:** keep the user's main model. Use a capable helper for parallel research
  and the strongest available model for independent expert reviews and consultations.

- **Choice tool:** ask with `ask_question`, `is_multi_select: true` unless the options exclude each other; put
  `(Recommended)` first, unnumbered and without an "Other" option (the UI adds both). Write the option blocks in chat
  in the same turn so they appear above the dialog.
- **Hooks:** besides the git hook for commit messages, `~/.gemini/config/hooks/hawk/no_ai_in_pr.py` (registered
  in `~/.gemini/config/hooks.json` on `run_command`) blocks a GitHub PR, issue or release command whose text names an AI;
  `~/.gemini/config/hooks/hawk/no_secret_output.py` (on `run_command`, `view_file` and `read_file`) blocks a command or
  file read that would print a secret (rule 28).
- **AGENTS.md and GEMINI.md:** Antigravity loads `AGENTS.md` and `GEMINI.md` up to 24 KB per file. Keep shared project
  rules in `AGENTS.md`; in a repository where rules exist only in `CLAUDE.md` or `GEMINI.md`, read them at the start and
  set the project up as rule 13 says.
- **Hawk CLI tools (`~/.hawk-tools/*.py`):** these scripts live outside the workspace, so when `run_command` fails in
  the sandbox with `Operation not permitted`, retry that single command with `BypassSandbox: true`. For
  `submit-review.py`, write the UTF-8 JSON to the conversation's `scratch/` directory and pass `--file "<path>"`.
