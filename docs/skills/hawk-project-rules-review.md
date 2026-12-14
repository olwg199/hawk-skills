# hawk-project-rules-review

Checks one project's agent rules and agent config against your global rules.

## When to use

- Ask to compare project agent rules or settings with your global rules.
- Not for the global or per-computer rules ([hawk-environment-setup](hawk-environment-setup.md)) or for writing or
  migrating project docs ([hawk-docs](hawk-docs.md)).

## How it works

- Reads `AGENTS.md`, `CLAUDE.md`, `CODEX.md`, `GEMINI.md`, `CLAUDE.local.md`, `.agents/rules/*.md`, nested rule files
  and everything they import or link. Compares project and global agent settings, including Codex hooks.
- Reports rules that repeat or contradict the global ones, stale paths and commands, layout gaps, and settings that
  undo global protections, as [rules comparison](../rules-comparison.md) says.
- Changes nothing until you pick Apply; then edits only the project files in its plan, never the global rules, and
  does not commit. Contradictions are always your call.

## Invoke

- Claude Code / Antigravity: `/hawk-project-rules-review`
- Codex: `$hawk-project-rules-review`

The full workflow is in [SKILL.md](../../skills/hawk-project-rules-review/SKILL.md).
