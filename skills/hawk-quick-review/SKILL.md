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

Provide a strictly read-only pre-commit review in three phases: assign investigation, gather evidence, then adjudicate
in the current main agent. Researchers own discovery, including the compatibility evidence; the main agent sends the
work, verifies each candidate they return by reading whatever that candidate needs, and makes every final decision
(filtering, severity, compatibility status, readiness). A small diff outside the risky areas is reviewed by the main
agent alone ([who reviews](#host-behavior-and-researcher-models)). In delegated mode it does not search for findings of its own,
but a defect it notices while verifying goes through the same gate. Never edit files, write tests, post GitHub comments, or
run builds/typechecks/tests unless the user explicitly asks for verification.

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
  `fresh` keeps that scope. Never widen the scope when attribution is unclear.
- **All or full:** review the whole uncommitted change set only when `all` or `full` explicitly describes the
  review scope, including “review all uncommitted changes”. Ignore incidental uses such as “check all error paths”.
- **Other scopes:** `staged` selects the index plus any eligible untracked files explicitly named for inclusion.
  “Only the latest changes” selects this chat's remaining
  edits since its previous review, or the chat default for a first review. Explicit “only”, “just” or “limit to”
  paths/globs select those paths. Apply path limits within any other explicit scope.
- **Directives:** single-agent or sub-agent requests, “no questions”, explicit verification commands and named
  untracked files to include. Never stage, unstage or stash changes for a review.
- **Focus notes:** concerns to emphasize across all reviewers (default "general review"); never suppress serious issues
  outside focus.

## Host behavior and researcher models

**Who reviews:** measure the eligible diff with
`python "$HOME/.hawk-tools/diff-size.py" --max-files 10 --max-lines 300 [--staged] -- <eligible paths>`, which counts
untracked files and their lines too; name the paths unless the scope is `all` or `full`. If the script cannot run,
count with `git diff --shortstat` plus the eligible untracked files and their lines.

- **Main agent alone:** only when the measure is within the size limit and the change touches none of the risky
  areas below.
- **Risky areas:** access or permission checks; input that reaches queries, commands or file paths; secrets;
  code that reads, computes or stores payments or money amounts; database schema, migrations or data changes. A
  change here always gets a dedicated researcher for that area at High reasoning, even when it is one line, only
  additive or looks obvious; the main agent never reviews a risky area alone.
- **Otherwise:** at least one fresh researcher (compact assignment only, never chat history; no fork).
- **Repeat reviews:** in a later review in the same chat, reuse the earlier reviews' assignments. Skip an assignment
  only when its last two reviews in this chat found nothing in it and none of its files changed since, and list it on
  the report's Not re-reviewed line; one empty review is not enough. Otherwise run the whole assignment again, not
  only the changed files, and decide who reviews them by Who reviews, measuring only the files of the assignments to
  run again. A review the main agent did alone counts as one assignment. When the earlier reviews are no longer
  visible in the chat, review everything. The knowledge and agent compatibility pass always covers the whole change,
  even when the docs assignment is skipped.
- A user's single-agent or sub-agent request overrides this. If delegation is unavailable, review alone and explain
  the fallback once.

- **Model tier:** routine researcher uses the host's middle tier (never cheapest). Stronger researcher uses a higher
  tier for a named consequential unresolved question or in place of High, as Reasoning says; report why it was needed.
- **Role:** every researcher, at any model tier, uses the host's lean read-only reviewer role when one exists (file
  reading, search and read-only shell only), with the chosen model passed when the role's default differs; never a
  general-purpose agent that loads every tool. Use a general agent only when no such role exists.
- **Reasoning:** choose effort separately from the model for each assignment. Keep the main agent's settings,
  full coverage and evidence requirements unchanged.
  - **Medium** is the default for UI behavior, application logic, APIs, data access and refactoring.
    When in doubt between Low and Medium, use Medium.
  - **Low** only for low-risk changes whose correctness can be checked locally, such as static styling,
    copy, simple documentation or mechanical edits.
  - **High** for every researcher of a risky area in Who reviews and for work involving access decisions, payment
    processing, financial integrity, complex concurrency or transactions, migrations risking data loss, complex
    cross-system dependencies or a consequential unresolved question. Name the specific risk or question
    before assigning High. Outside the risky areas, file count or the presence of an API, database or auth code
    alone never qualifies. Assign High directly when warranted. Any or all reviewers may use it without extra approval.
  - **Higher tier instead of High:** when an assignment would run at High on the middle-tier model, run it on the
    next higher tier at Medium instead (in Claude Code: Opus at Medium, not Sonnet at High).
- **Host support:** explicitly request the chosen effort when possible. If unavailable, use the nearest
  suitable standard level. Never upgrade to High as a fallback. If the host controls effort, report that
  limitation and any known fallback.
- **Narrow assignment:** a delegated diff in one component or a few files gets one researcher with a short question; the
  brief and what the researcher reads follow [phases and routing](references/workflow.md#phase-2--research-assignment).

## Knowledge and agent compatibility pass

Run one bounded compatibility pass per review. In delegated mode one researcher selects the path after reading
the diff and gathers the evidence. Only the agent performing a full pass loads the full reference. The main agent
checks coverage, verifies reported candidates and resolves specific gaps without repeating the pass.
It decides the status and performs the pass itself in single-agent mode or on an empty diff.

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

Review mode: single agent — 4 of 10 files, 120 of 300 lines, no risky area.  *(only when no researcher ran; say why)*
Scope: this chat's uncommitted changes.  *(state the actual scope, including any limits)*

Reviewers: <count in digits> · <assignment, model, reasoning and reason for each High>.  *(Always include this
separate line, even for one reviewer. Use 0 when none ran. Include replacements and escalations.
[Check child session metadata](references/workflow.md#phase-3--main-agent-adjudication) before grouping
identical settings. Label each unconfirmed field as requested or unknown.)*

Findings:  *(or "No issues found.")*

- **F1 · P1 · `path/to/File.swift:42` — short title in plain words**
  - **What breaks:** concrete trigger and incorrect observable outcome.
  - **Why it matters:** impact, and `confirmed` or `inferred`. For security findings, state who can do what
    and which data or operation is at risk. Distinguish possible harm from observed harm.
  - **Fix:** smallest coherent repair, location, and cost.

Knowledge and agent compatibility: passed.  *(or blocked / not verified, with finding IDs or open question)*

Ready to commit the requested scope from review perspective.  *(Only when ready. Use "Ready to commit from review perspective." only for unrestricted `all` or `full` reviews.)*

Not reviewed (outside requested scope): `path/to/Other.swift`.  *(only when scoped)*

Not re-reviewed: `path/or/area` — clean in the last two reviews in this chat and unchanged since.  *(only on repeat reviews)*

Untracked files not fully reviewed: `notes/tmp.md` — scratch file.  *(only when present)*

Not verified on a device: `<file>` — <changed behavior or setting> — <action to try and expected result>.
*(Use one complete line per check, including the file even when named in Scope. For keyboard changes, check
that the active input stays visible and the form action stays visible and usable with the keyboard open.)*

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
