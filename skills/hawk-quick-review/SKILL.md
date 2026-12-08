---
name: hawk-quick-review
description: >-
  Review local uncommitted changes before a commit: reviewer perspectives picked
  from what changed, fresh researchers and main-agent judgment, evidence-backed
  findings, simplification leads, test ideas, a knowledge and agent
  compatibility check, and a suggested commit message. Use only when the user
  explicitly asks to review local code, changes, or the worktree before commit,
  or invokes `$hawk-quick-review` or `/hawk-quick-review`. Do not auto-use for
  general questions about review practices or review skills.
allowed-tools: Bash(git diff:*), Bash(git status:*), Bash(git log:*)
---

# Hawk Quick Review

Provide a strictly read-only pre-commit review in three phases: assign investigation, gather evidence, then adjudicate
in the current main agent. Researchers own discovery; the main agent owns targeted source verification and every final
decision (filtering, severity, compatibility status, readiness). Never edit files, write tests, post GitHub comments, or
run builds/typechecks/tests unless the user explicitly asks for verification.

Read [shared review core](references/review-core.md) for lenses, defect criteria, priority (`P1`–`P3`), and inline
comments; read [phases and routing](references/workflow.md) for Phase 1–3 details and
[adjudication](references/adjudication.md) before Phase 3 (or before reviewing in single-agent mode). Before acting on
an unclear request, follow [unclear requests](references/report-format.md#unclear-requests).

## Invocation focus

Invocation text: $ARGUMENTS

If empty or literal placeholder (e.g. Codex), use text after the skill name in the user's message. Chat context supplies
only the intent snapshot and the file list for "only the latest changes". Sort text into:

- **Scope:** default is all uncommitted changes (staged + unstaged vs `HEAD`, plus eligible untracked files), even right
  after earlier fixes. `staged` reviews only staged changes. Paths/globs with "only"/"just"/"limit to" narrow scope.
  "Only the latest changes" covers files edited in this chat since its previous review (if none, report
  `Nothing changed since the previous review.`; if unclear, review all and say so).
- **Directives:** single-agent / sub-agent requests, "no questions", explicit verification commands, untracked files to
  include. (`fresh` and `full` mean the default.)
- **Focus notes:** concerns to emphasize across all reviewers (default "general review"); never suppress serious issues
  outside focus.

## Host behavior and researcher models

Every non-empty review goes to at least one fresh researcher (compact assignment only, never chat history; no fork),
unless single-agent mode is requested or delegation is unavailable (explain fallback once).

- **Model tier:** routine researcher uses the host's middle tier (never cheapest; if chat is below middle, use chat's
  model). Stronger researcher uses a higher tier only for a named consequential unresolved question (never above chat's
  model; report why it was needed). In Codex, use `high` reasoning where supported. Report actual fallback if requested
  settings cannot be selected.

## Knowledge and agent compatibility pass

Run a bounded compatibility pass on every invocation, even on an empty diff:

- **Fast path:** when the eligible diff touches only implementation/test code with no changes to docs, instruction files,
  scripts/commands, or public behavior/contracts, verify only applicable startup instructions (`AGENTS.md` under 24 KB,
  working `CLAUDE.md` `@AGENTS.md` import) without loading the full compatibility reference.
- **Full pass:** when the diff touches docs, instructions, commands, placement, migrations, or public behavior/contracts
  (or when the diff is empty with an explicit docs/setup target), read
  [knowledge and agent compatibility](references/knowledge-compatibility.md) and run its scoped checks.

Report **Knowledge and agent compatibility** as `passed`, `blocked`, or `not verified` in one line (with finding IDs or
open question; never list inspected paths). `blocked` and `not verified` prevent readiness.

## Output

Format per [report and question format](references/report-format.md): short sections and bullet lists, no tables/JSON/
fenced code blocks unless needed, no closing question, omit conditional lines when inapplicable. Attach inline comments
per [shared review core](references/review-core.md).

---

### Code review

Review mode: single agent — delegation is unavailable in this host.  *(only when non-default)*
Scope: staged changes only.  *(only when scoped)*

Findings:  *(or "No issues found.")*

- **F1 · P1 · `path/to/File.swift:42` — short title in plain words**
  - **What breaks:** concrete trigger and incorrect observable outcome.
  - **Why it matters:** impact, and `confirmed` or `inferred`.
  - **Fix:** smallest coherent repair, location, and cost.

Knowledge and agent compatibility: passed.  *(or blocked / not verified, with finding IDs or open question)*

Ready to commit from review perspective.  *(only when all readiness conditions hold; or "Ready to commit the requested scope from review perspective.")*

Not reviewed (outside requested scope): `path/to/Other.swift`.  *(only when scoped)*

Untracked files not fully reviewed: `notes/tmp.md` — scratch file.  *(only when present)*

Nice-to-have simplification leads:  *(only when present)*

- **S1 `path/to/Helper.swift:14`** — what to change and what it gives; optional.

Suggested tests:  *(only when present)*

- **T1 `path/to/Mapper.swift:31`** — scenario and regression value.

Suggested commit message: Add resilient status mapping for imported orders.

Generated with hawk-quick-review

---

For an empty eligible change set, report `Nothing to review.` (or `Nothing changed since the previous review.`), still
output the compatibility line and its findings, and omit the commit message.
