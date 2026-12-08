# Instruction layout and legacy record migration

Read this reference only when the user explicitly asks to organize shared agent instructions (`AGENTS.md`, `CLAUDE.md`,
`docs/working-with-agents.md`) or migrate legacy `.codex/` / `.build/` records to `docs/generated/<skill>/`. Ordinary
documentation requests do not authorize record migration or unrelated instruction restructuring.

Read the shared [instructions and migration specification](agent-instruction-layout.md) alongside this file. Use
project evidence; no online platform research or vendor-documentation dates are required. Production code, tests,
installation, global settings, commits, and external mutations remain outside this workflow unless separately requested.

## Shared agent instructions

- Keep essential project-wide rules directly in `AGENTS.md` (under 24 KB so Antigravity loads it in full), shared
  through `CLAUDE.md`'s actual `@AGENTS.md` import. Put detailed area-specific guidance under `docs/` and link it with
  read conditions. `CODEX.md` and `GEMINI.md` remain optional and are neither created nor required.
- Preserve essential-rule meaning, host conditions, and directory scope. Before changing any rule file (`AGENTS.md`,
  `CLAUDE.md`, instruction docs), show the new wording and wait for the user's yes ([rule files](doc-writing.md#rule-files)).
- Support Codex, Claude Code and Antigravity as the standard. When organizing agent setup, create or refresh the
  **Knowledge and agent compatibility** section in the relevant working-with-agents page (default
  `docs/working-with-agents.md`): one line each with a link for startup rules and imports, scoped docs and knowledge,
  project skill installation if used, and handoff/concurrent-edit ownership. Never copy rules, commands or doc lists
  into it; record a gap only when one exists, and do not claim runtime host execution from static file inspection.

## Requested record migration

Run only when the user explicitly requests migrating legacy records (`.codex/`, `.build/`):

1. Inspect destination conflicts before copying. Follow the destination mapping in
   [agent-instruction-layout.md](agent-instruction-layout.md).
2. Copy complete records unchanged using native file-copy commands and verify byte/content equality before any edit.
   Never recreate records from generated text.
3. Edit only references, paths, or routing required by the new structure. Preserve recorded knowledge with the same
   meaning and level of detail; knowledge corrections are separate work. Keep existing record formats, IDs, and
   filenames unless the new structure requires a rename.
4. Create `docs/generated/README.md` if the migration uses that folder and its notice is missing (skills maintain these
   working records; humans may read them; current source and project instructions take precedence).

## Verify and report

- Check local links, imports and case, actual commands/source references, essential startup-rule preservation, and
  directory scope. Do not run mutating setup commands just to validate their documentation.
- For migration, report source/destination paths, the pre-edit equality check (`pass` or `fail`), targeted structural
  changes, and check the final diff for preserved knowledge.
- Report **Knowledge and agent compatibility** as `passed`, `blocked`, or `not verified`, listing any concrete gaps.
  Blockers prevent readiness. Do not run a separate review, install a hook, or commit automatically.
