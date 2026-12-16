---
name: hawk-quick-review
description: >-
  Review this chat's uncommitted changes before a commit by default, or all
  uncommitted changes on an explicit all or full request. Choose reviewers based on
  what changed, verify findings, check knowledge and agent compatibility, and
  suggest simplifications, tests and a commit message. Use only when the user
  explicitly asks to review local code, changes, or the worktree before commit,
  or invokes `$hawk-quick-review` or `/hawk-quick-review`. Do not auto-use for
  general questions about review practices or review skills.
allowed-tools: Bash(git diff:*), Bash(git status:*), Bash(git log:*), Bash(python *diff-size.py*)
---

# Hawk Quick Review

This is a strictly read-only pre-commit review. The main agent reviews its own areas, verifies each delegated
candidate against the relevant evidence and makes every final decision (filtering, severity, compatibility
status, readiness). Apply the same gate to defects noticed during verification. Never edit files, write tests,
post GitHub comments, or run builds/typechecks/tests unless the user explicitly asks for verification.

Read [shared review core](references/review-core.md) for lenses, defect criteria, priority (`P1`–`P3`), and inline
comments; read [phases and routing](references/workflow.md) for Phase 1–3 details and
[adjudication](references/adjudication.md) before Phase 3 (or before reviewing in single-agent mode). Before acting on
an unclear request, follow [unclear requests](references/report-format.md#unclear-requests).

## Invocation focus

Invocation text: $ARGUMENTS

If the invocation text is empty or a literal placeholder, use the entire user request.
Strip the skill name only when it starts the request as a command.
Carry the original goal, intended limits and project constraints into every assignment. Use the current chat to
identify edits. Compare prior findings only during adjudication. Keep researchers independent of previous reports.

- **Default:** review only uncommitted edits attributable to this chat, including earlier turns and fixes.
  `fresh` keeps that scope. Never widen the scope when attribution is unclear. An edit outside the scope appears only
  on the Not reviewed line, with a note when it will go into the same commit; never diagnose it, rate it, suggest a
  fix or a test for it, or make it a finding, even when it looks wrong.
- **All or full:** review the whole uncommitted change set only when `all` or `full` explicitly describes the
  review scope, including “review all uncommitted changes”. Ignore incidental uses such as “check all error paths”.
- **Other scopes:** `staged` selects the index plus any eligible untracked files explicitly named for inclusion.
  “Only the latest changes” selects this chat's remaining edits since its previous review, or the chat default for a
  first review. Explicit “only”, “just” or “limit to” paths/globs select those paths; apply them within any other scope.
- **Directives:** single-agent or sub-agent requests, “no questions”, explicit verification commands and named
  untracked files to include. Never stage, unstage or stash changes for a review.
- **Focus notes:** concerns to emphasize across all reviewers (default "general review"); never suppress serious issues
  outside focus.

## Host behavior and researcher models

**Coverage:** measure the eligible diff with
`python "$HOME/.hawk-tools/diff-size.py" --max-files 10 --max-lines 300 [--staged] -- <eligible paths>`, which counts
untracked files and their lines too; name the paths unless the scope is `all` or `full`. Run it as a command of its
own from the repository folder, never joined to `cd` or another command. If the script cannot run, count with
`git diff --shortstat` plus the eligible untracked files and their lines.

Use size and risk to plan coverage. Inspect affected access checks, input reaching queries, commands or
paths, secrets, payments, schema and data changes. Size and domain alone never trigger delegation.

**Who reviews:** apply these rules on every host.

- **Direct review:** the main agent handles straightforward changes, including financial and security checks.
- **Parallel research:** delegate substantial independent work only when it saves time or context after handoff
  and verification. Give each researcher a fresh context and a compact assignment, without chat history or a fork.
- **Independent expert review:** always assign an expert for complex migrations or complex changes spanning
  systems, such as a multi-step conversion of stored data or a contract change across producers and consumers.
  Have the expert trace the end-to-end contract, including recovery after interruption where applicable.
  Group related risks in one assignment. For other changes and follow-ups, require an expert only when
  potential harm is serious and verification is genuinely difficult. Inspect the code and contract first,
  then name both the harm and the complexity. Use fresh context for expert reviews too.
- **Repeat reviews:** in a later review in the same chat, reuse the earlier reviews' assignments. Skip an assignment
  only when its last two reviews in this chat found nothing in it and none of its files changed since, and list it on
  the report's Not re-reviewed line; one empty review is not enough. Otherwise run the whole assignment again, not
  only the changed files, and decide who reviews them by Who reviews, measuring only the files of the assignments to
  run again. A review the main agent did alone counts as one assignment. Earlier reviews the user describes or
  quotes in the request count as visible; only when no account of them is in the chat, review everything. The
  knowledge and agent compatibility pass always covers the whole change, even when the docs assignment is skipped.
- A user's single-agent or sub-agent request overrides this. If delegation is unavailable, review alone and explain
  the fallback once.

**Model selection:** keep the main agent's settings. Use the host's configured model, role and reasoning
for each assignment. Prefer a lean read-only role with file access, search and read-only shell. If no
suitable role is configured, use a capable helper for parallel research or a stronger reviewer for expert
work. Request the selected effort where supported. Otherwise use the nearest standard level without an
automatic upgrade to High. Report any host limitation or fallback. Keep coverage and evidence requirements unchanged.

- **Narrow assignment:** a delegated diff in one component or a few files gets one researcher with a short question; the
  brief follows [phases and routing](references/workflow.md#phase-2--research-assignment).

## Knowledge and agent compatibility pass

Run one bounded compatibility pass per review. The main agent owns it unless explicitly assigned to one
researcher. Only the agent running a full pass loads the full reference. The main agent checks coverage,
verifies candidates, resolves specific gaps without repeating the pass and always decides the status.

- **Fast path:** when the eligible diff touches only implementation/test code with no changes to docs, instruction files,
  scripts/commands, or public behavior/contracts, the pass verifies only applicable startup instructions
  (`AGENTS.md` under 24 KB, working `CLAUDE.md` `@AGENTS.md` import) without loading the full compatibility reference.
- **Full pass:** when the diff touches docs, instructions, commands, placement, migrations, or public behavior/contracts
  (or when the diff is empty with an explicit docs/setup target), the pass runs the scoped checks of
  [knowledge and agent compatibility](references/knowledge-compatibility.md) and returns candidates.

Report **Knowledge and agent compatibility** as `passed`, `blocked`, or `not verified` in one line (with finding IDs or
open question; never list inspected paths). `blocked` and `not verified` prevent readiness.

## Output

Format per [report and question format](references/report-format.md): short sections and bullet lists, no tables/JSON/
fenced code blocks unless needed, no closing question, omit conditional lines when inapplicable. Attach inline comments
per [shared review core](references/review-core.md).

---

### Code review

Review mode: single agent — 4 files, 120 changed lines, directly verifiable.  *(only when no researcher ran; say why)*
Scope: this chat's uncommitted changes.  *(state the actual scope, including any limits)*

Reviewers: <count in digits> · <assignment, model, reasoning and reason for each expert review or High>.  *(Always, 0 when none ran;
include replacements and escalations. [Check child session metadata](references/workflow.md#phase-3--main-agent-adjudication)
before grouping identical settings; label each unconfirmed field as requested or unknown.)*

Findings:  *(or "No issues found.")*

- **F1 · P1 · `path/to/File.swift:42` — short title in plain words**
  - **What breaks:** concrete trigger and incorrect observable outcome.
  - **Why it matters:** impact, and `confirmed` or `inferred`. For security findings, state who can do what
    and which data or operation is at risk. Distinguish possible harm from observed harm.
  - **Fix:** smallest coherent repair, location, and cost.

Knowledge and agent compatibility: passed.  *(or blocked / not verified, with finding IDs or open question)*

Ready to commit the requested scope from review perspective.  *(Only when ready. Use "Ready to commit from review perspective." only for unrestricted `all` or `full` reviews.)*

Not reviewed (outside requested scope): `path/to/Other.swift`.  *(only when scoped; add "goes into the same commit" for an edit sharing a reviewed file)*

Not re-reviewed: `path/or/area` — clean in the last two reviews in this chat and unchanged since.  *(only on repeat reviews)*

Untracked files not fully reviewed: `notes/tmp.md` — scratch file.  *(only when present)*

Not verified on a device: `<file>` — <changed behavior or setting> — <action to try and expected result>.
*(One complete line per check, naming the file even when Scope names it. For keyboard changes, check that the active
input and the form action stay visible and usable with the keyboard open.)*

Nice-to-have simplification leads:  *(only when present)*

- **S1 `path/to/Helper.swift:14`** — what to change and what it gives; optional.

Suggested tests:  *(only when present)*

- **T1 `path/to/Mapper.swift:31`** — scenario and regression value.

Suggested commit message: Add resilient status mapping for imported orders.

Generated with hawk-quick-review

---

For an empty chat scope, report `No uncommitted changes from this chat.` Use `Nothing changed since the previous review.`
for an empty latest scope and `Nothing to review.` for other empty scopes. If attribution is uncertain, report the gap
instead of claiming nothing changed. Still run the compatibility pass and omit readiness and the commit message.
