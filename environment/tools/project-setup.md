# Project setup and line endings (rules 13 and 24)

Read before your first file change in a git project when setting up `.gitattributes`, `.editorconfig`, `AGENTS.md`,
`CLAUDE.md` or `GEMINI.md`, or when handling line endings.

## Project setup (rule 13)

Before your first file change in a git project, bring it in line with rules 24 and 25, list each change in the report
and leave it uncommitted:

- Add the missing line-ending entries to `.gitattributes` and `.editorconfig` (creating them if needed).
- Create or repair the `@AGENTS.md` import in `CLAUDE.md`.
- Move rules found only in `CLAUDE.md` or `GEMINI.md` into `AGENTS.md` word for word.

**Ask first** before:
- Resolving any contradiction between `CLAUDE.md`, `GEMINI.md` and `AGENTS.md`.
- Anything that renormalizes the repository: converting existing files, or adding the line-ending entries while
  `git ls-files --eol` shows files stored as `i/crlf`.

## Line endings (rule 24)

- Text files use LF; `.bat` and `.cmd` use CRLF.
- In `.gitattributes`:
  - `* text=auto eol=lf`
  - `*.bat text eol=crlf`
  - `*.cmd text eol=crlf`
- In `.editorconfig`: `end_of_line = lf`, and `end_of_line = crlf` for `*.bat` / `*.cmd`.
- Write and edit text files only with the agent's edit tools, never with PowerShell `Set-Content`, `Add-Content`,
  `Out-File` or `>` (they write CRLF and mix endings in LF files).
- Python's `write_text` on Windows also writes CRLF: write bytes or pass `newline="\n"`.
- If a file you changed has mixed endings, convert it to the project's style; in Claude Code the `eol_guard.py` hook
  does it after each edit.
