---
name: hawk-knowledge-transfer
description: >-
  Create or refresh human-readable project documentation and shared agent
  instructions from verified project evidence. Use only when the user explicitly
  invokes or names hawk-knowledge-transfer, including $hawk-knowledge-transfer
  and /hawk-knowledge-transfer. Do not auto-trigger from ordinary documentation,
  organization, handoff, or build requests when this skill is not requested.
---

# Hawk Knowledge Transfer

Work only when this skill is explicitly requested. Update documentation and
project instructions within the requested scope. Explicit skill invocation does
not authorize unrelated instruction restructuring or record migration; migration
needs an explicit request to relocate existing records. Production code, tests,
installation, global settings, commits, and external mutations remain outside
this workflow unless separately requested.

## Scope and evidence

Invocation text: $ARGUMENTS

If that line is empty or shows a literal placeholder (for example in Codex), use any text after the skill name in the user's message.

Use the named area, recent task, or supplied records as the scope. Document the
whole project only when requested. Resolve scope from the request and existing
context; ask a targeted question only when it cannot be resolved or a material
conflict changes the work. Follow the user's detail and organization preferences,
otherwise reuse the existing docs layout and write concise explanations.

Read applicable `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`, and linked scoped
instructions. Read `CODEX.md` and `GEMINI.md` only if present. Inspect relevant existing docs,
indexes, current code, configuration, and verification results. Discover needed
legacy `.codex/` memory and `.build/` records when canonical records are absent.
Past records are evidence of previous work, not proof of current behavior.
Do not load the whole archive or copy transcripts, raw logs, secrets, or private
reasoning into documentation.

Read the shared [instructions and migration specification](references/agent-instruction-layout.md)
for every run. Use project evidence; this skill does not require online platform
research, vendor-documentation claims, or publication/verification dates.

## Documentation and instructions

Keep human explanations under `docs/`, following existing names; use
`docs/README.md` for navigation when none exists and create missing folders when
needed. Update existing pages rather than making duplicates. Preserve manual
material and confirmed decisions; label incomplete implementation and uncertainty,
and do not invent rationale. Correct demonstrated stale facts only within the
requested documentation scope, separately from any record migration.

Docs and sections this run writes follow [doc-writing rules](references/doc-writing.md).
Existing docs and records are not rewritten to match them, and migrated records
keep their content as described below. A split the user asked for needs no
second approval; rule-file wording is shown first, as below.

Keep essential project-wide rules directly in `AGENTS.md` (under 24 KB so Antigravity loads it without truncation). Share them through
`CLAUDE.md`'s actual `@AGENTS.md` import. Put detailed area-specific guidance in
docs and link it with read conditions. Preserve essential-rule meaning, host
conditions, and directory scope when organizing instructions. `CODEX.md` and
`GEMINI.md` remain optional and are neither created nor required.

Support Codex, Claude and Antigravity as the standard. Create or refresh the Knowledge
and Codex/Claude compatibility section in the relevant working-with-agents page,
defaulting to `docs/working-with-agents.md`. Name, one line each with a link, the
files that carry startup rules and imports, where scoped docs and knowledge live,
project skill installation if used, and handoff/concurrent-edit ownership. Never
copy rules, commands or doc lists into it; record a gap only when one exists, and
do not claim either host executed from file inspection alone.

Only the coordinator edits shared docs, instructions, and records. Coordinate
ownership with existing writers. Perform clearly requested doc edits directly, then
report them for Git review. Before changing a rule file (`AGENTS.md`, `CLAUDE.md`,
instruction docs), show the new wording and wait for the user's yes
([rule files](references/doc-writing.md#rule-files)).

## Requested record migration

Apply the shared specification's native-copy and verification procedure only
when record migration is explicitly requested. Copy complete records unchanged,
verify equality, then edit only references, paths, or routing required by the new
structure. Preserve recorded knowledge with the same meaning and level of detail;
knowledge corrections are separate work. Never recreate records from generated
text. Inspect destination conflicts before copying. Follow the Hawk destination
mapping in the specification and repair actual links without rewriting history.

Create `docs/generated/README.md` if the migration uses that folder and its notice
is missing. Explain that skills maintain these working records, humans may read
them, and current source and project instructions take precedence. Keep existing
record formats, IDs, and filenames unless the new structure needs a rename.

## Verify and report

Check local links, imports and case, actual commands/source references, essential
startup-rule preservation, and directory scope. For migration, report the
source/destination paths, the equality check before edits as pass or fail, and the
targeted structural changes. Check the final diff for preserved recorded knowledge.
Do not execute mutating setup commands just to validate their documentation.
When the work settles open questions, work items or decisions in other project docs, close them as
[after work](references/doc-writing.md#after-work) says.

Write the report as [report and question format](references/report-format.md) describes; every gap is a finding.
Report changed paths and outcomes, migration results when applicable, the `Docs:` line from after work, and
Knowledge and Codex/Claude compatibility as `passed`, `blocked`, or `not verified`.
List concrete unresolved gaps and their repair. Blockers prevent readiness.
Do not run a separate review, install a hook, or commit automatically.
