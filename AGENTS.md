# Project instructions

- Personal skills in this repo must use the `hawk-` prefix for folder names, `name:` frontmatter, and documented slash commands.
- When changing install or update behavior, update both `install.sh` and `install.ps1` in the same change unless the change is explicitly platform-specific.
- Keep the installers behaviorally equivalent where possible, but use native platform mechanisms: Bash for macOS/Linux and PowerShell for Windows. Do not make the Windows installer depend on Bash, Git Bash, or WSL.
- Installer cleanup must only remove links or tracked copies created by this repo, and must leave unrelated user skills alone.
- Keep essential project-wide rules directly in `AGENTS.md`; `CLAUDE.md` imports them with `@AGENTS.md`. Put detailed area-specific guidance under `docs/` and say when to read it. Never demote an always-applicable rule to an on-demand docs link.
- Skill reports and questions follow `docs/report-format.md` (packaged into every skill): the user's language, every problem as a full block, minor items one line, no closing question after finished work, and questions in its shape. Keep it host-neutral for Claude Code, Codex and Antigravity.
- `environment/` is the owner's personal agent environment (global Claude, Codex and Antigravity rules, commit and PR hooks), applied only by `hawk-environment-setup` through `environment/environment.py`; the skills installers and `hawk-skills-update` never apply it. Rules all agents share live once in `environment/rules.md`; `environment/claude/rules.md`, `environment/codex/rules.md` and `environment/antigravity/rules.md` hold only what one agent alone needs, instructions agents read only before using one tool live in `environment/tools/` (listed in rule 27 of `environment/rules.md`), and never add credentials, session files, user names, home or drive paths: machine-specific rules belong in `~/.hawk-environment/local/`, and `environment/install.ps1 -Mode check` must show no `PRIVATE` line before a commit.
- `CODEX.md` and `GEMINI.md` are optional. Their absence never blocks work or review.
- New skill working records belong under `docs/generated/<skill>/`; human documentation belongs under `docs/`. Migrate existing records only when requested, using native file-copy commands and checking copy integrity before targeted structural edits. Preserve recorded knowledge with the same meaning and level of detail.
- Migrate legacy `.codex/` / `.build/` records only when the user explicitly requests migration (through `hawk-docs` migration mode); ordinary documentation requests never authorize record migration.
- When reviewing local changes, always include Knowledge and agent compatibility; concrete scoped defects block readiness. Only the coordinator edits shared documentation and instructions.

For skill authoring or README changes, read [authoring conventions](docs/project-rules.md).
For documentation or agent setup changes, read the [shared layout](docs/agent-instruction-layout.md)
and [working-with-agents guide](docs/working-with-agents.md).
