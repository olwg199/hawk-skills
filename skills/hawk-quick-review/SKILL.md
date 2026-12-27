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
allowed-tools: Bash(git diff:*), Bash(git status:*), Bash(git log:*), Bash(python *diff-size.py*), Bash(python3 *diff-size.py*), Bash(python *submit-review.py*), Bash(python3 *submit-review.py*), Bash(python *format-question.py*), Bash(python3 *format-question.py*)
---

# Hawk Quick Review

This is a strictly read-only pre-commit review. The main agent reviews its own areas, verifies each delegated
candidate against the relevant evidence and makes every final decision (filtering, severity, compatibility
status, readiness). Apply the same gate to defects noticed during verification. Never edit files, write tests,
post GitHub comments, or run builds/typechecks/tests unless the user explicitly asks for verification.
In Claude Code read files with the file-reading tool, never with `cat` or a shell loop, and run `git` and
the tools named here one command at a time, never joined with `cd`, `;`, `&&` or a loop: its command check
refuses those.

## First step: get the review rules

Start every review, including small, solo and repeat ones, with this command from the project root, before any `git`
command or project file (`python` on Windows):

```bash
python3 "$HOME/.hawk-tools/submit-review.py" --start
```

It prints the [shared review core](references/review-core.md) (lenses, defect criteria, priority `P1`–`P3`, inline
comments), [phases and routing](references/workflow.md) (Phase 1–3 details) and [adjudication](references/adjudication.md)
(the final finding gate, simplification leads, test suggestions), then a start number. Follow those rules; this file
does not repeat them. If the output is cut, read the rest from the paths it names. The review is accepted only with that
number.

Read other references only when a step calls for them. Before acting on an unclear request, follow
[unclear requests](references/report-format.md#unclear-requests).
For clear solo reviews, skip delegation, `report-format.md` and detailed submission guides.
The tool renders the full finding blocks. If a decision blocks review, follow
[Questions](references/report-format.md#questions) before asking.

Where the host permits, group independent reads and checks in one step once their scope is known.
Keep standalone commands separate and check each result. Never preload files for a later decision.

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
`python3 "$HOME/.hawk-tools/diff-size.py" --max-files 10 --max-lines 300 [--staged] -- <eligible paths>`
(`python` on Windows), which counts
untracked files and their lines too. Name the paths even for `all` or `full` when skipping assignments. Omit
paths only for an unrestricted whole-worktree review. Run it as a command of its
own from the repository folder, never joined to `cd` or another command. If the script cannot run, count with
`git diff --shortstat` plus the eligible untracked files and their lines.

Use size and risk to plan coverage. Inspect affected access checks, input reaching queries, commands or
paths, secrets, payments, schema and data changes. Size and domain alone never trigger delegation.

**Who reviews:** apply these rules on every host.

- **Direct review:** the main agent handles straightforward changes, including financial and security checks.
- **Parallel research:** delegate substantial independent work only when it saves time or context after handoff
  and verification. Give each researcher a fresh context and a compact assignment, without chat history or a fork.
- **Independent expert review:** always assign an expert, however small the diff, for a migration that converts
  stored data in several statements, for other complex migrations and for complex changes spanning systems, such as
  a contract change across producers and consumers.
  Have the expert trace the end-to-end contract, including recovery after interruption where applicable.
  Group related risks in one assignment. For other changes and follow-ups, require an expert only when
  potential harm is serious and verification is genuinely difficult. Inspect the code and contract first,
  then name both the harm and the complexity. Use fresh context for expert reviews too.
- **Repeat reviews:** before loading diffs or file contents, identify earlier assignments from this chat,
  including reviews the user describes or quotes. A solo review counts as one assignment. Without that history,
  review the entire selected scope.
  - Skip an assignment only if its last two reviews found nothing and none of its files changed since.
    List it under Not re-reviewed. If uncertain, rerun the whole assignment. Rerun every other assignment
    in full, measuring and routing only those being reviewed. If none remain, go straight to compatibility.
  - Exclude skipped areas from code diffs, searches, bulk reads and researcher context. To check a suspected
    defect in an active assignment, first identify the claim and the evidence needed, then read only the
    relevant part of skipped code. This does not reopen the assignment.
- A user's single-agent or sub-agent request overrides this. If delegation is unavailable, review alone and explain
  the fallback once.

Keep the main agent’s settings. Only when delegating, read [model selection and assignments](references/delegation.md) before launch.

## Knowledge and agent compatibility pass

Always check the whole eligible change, including skipped assignments. Read affected docs and instructions
even when skipped. Consult only the sections of skipped code needed to verify a specific compatibility claim.
Choose the compatibility path from the whole eligible change and applicable project instructions **before**
opening either compatibility reference. This choice affects only documentation and setup checks.
Always review the code, tests and affected callers with the same finding criteria.

- **Fast path:** for implementation and test changes alone, check applicable startup instructions
  (`AGENTS.md` under 24 KB and a working `CLAUDE.md` `@AGENTS.md` import). Stop the compatibility pass
  there. Skip both `knowledge-compatibility.md` and `agent-instruction-layout.md`. A new internal
  helper and its tests alone do not establish a public contract. Use this path for an empty diff
  without an explicit docs/setup target too.
- **Full pass:** use the [full compatibility checks](references/knowledge-compatibility.md) for affected
  docs or knowledge, instructions, scripts or commands, placement, migrations, public behavior or
  contracts, explicit docs/setup targets, or genuine uncertainty. Switch to this path if evidence
  emerges during review, even when only code changed.

The main agent owns this pass unless assigned to one researcher. Only the full-pass owner loads the
references. The main agent checks coverage, verifies candidates, resolves gaps without repeating
the pass and decides the status.

Report **Knowledge and agent compatibility** as `passed`, `blocked`, or `not verified` in one line (with finding IDs or
open question; never list inspected paths). `blocked` and `not verified` prevent readiness.

## Output

From the project root the coordinator must run
`python3 "$HOME/.hawk-tools/submit-review.py" --start-number <number>` (`python` on Windows; the number comes from
the [first step](#first-step-get-the-review-rules)) for every final review, as a command of its own, never joined to
`cd` or another command. The input options below are added to it. In Claude Code write the UTF-8 JSON with the file-writing tool to a file in the session's
temporary directory outside the project and pass `--file "<path>"` through the Bash tool.
In Codex on POSIX pass `--input-json '<JSON>'` in the same call (after `--eval` when requested).
Encode apostrophes as `\u0027`. Avoid heredocs and interactive stdin.
In Codex on PowerShell set `$OutputEncoding = [System.Text.UTF8Encoding]::new($false)` for the call
and pipe a single-quoted here-string to Python on stdin. Omit `--input-json`.
Other hosts can send JSON on stdin.
Write one line per text field in the user's language. Keep JSON separate from shell code. Never include
secrets or raw logs. This private submission and that file are the only report writes. Keep reports
concise and use the project's commit language (default English). Use this contract directly. Only for
missing details use `--guide review` or the [reference](references/submit-review.md).

```json
{"version":1,"type":"review","language":"en","scope":"this chat's uncommitted changes","reviewers":[],"single_reason":"One small local change","findings":[{"id":"F1","priority":"P1","file":"shop/cart.py","line":8,"title":"Discount is added","problem":"A 10% discount raises the total by 10%.","impact":"Customers are overcharged.","evidence":"confirmed","fix":"Subtract the discount in shop/cart.py:8; one line."}],"simplifications":[],"suggested_tests":[],"compatibility":"passed","ready":false,"commit":"Apply cart discounts as a reduction."}
```

- Required: `version: 1`, `type: review`, `language: en|ru`, `scope`, arrays `reviewers`, `findings`,
  `simplifications`, `suggested_tests` (empty if none), `compatibility`, boolean `ready` and `commit`.
  Use `all` or `full` only for unrestricted scope. For zero reviewers add `single_reason`.
  `commit` is one sentence that starts with an uppercase letter and ends with a period.
- F entries: `id, priority, file, line, title, problem, impact, evidence, fix`. `problem` gives the trigger
  and outcome, `impact` the harm, `fix` the repair location and cost. `evidence` is exactly `confirmed`
  or `inferred`, with nothing added. S/T entries: `id, file, line, summary`.
  Use project-relative paths and positive lines. Include `compatibility_note` with IDs or the question
  unless passed. Optional line arrays: `not_reviewed, not_re_reviewed, untracked, device, checks, limitations`.
  Put blocking gaps, skipped important files and required unrun checks in `limitations`.
- Correct rejected fields and retry without repeating review. Publish only accepted `report` with ID and
  [inline comments](references/review-core.md), no closing question. Only in requested eval mode add
  `--eval` and return just `review_id`. If unavailable, report the blocker without a substitute.

State the actual scope. Only list out-of-scope edits under Not reviewed, including a note when an edit
shares a file and will go into the same commit. Reconcile reviewer launches and [check child session
metadata](references/delegation.md#reviewer-accounting) only if reviewers ran. Explain each expert or High assignment.
Include concrete security impact and distinguish observed harm from possible harm. For device-only checks,
name the file, action and expected behavior. For keyboard changes check visibility of the active input and
visibility and usability of the form action with the keyboard open.

For an empty chat scope, report `No uncommitted changes from this chat.` Use `Nothing changed since the previous review.`
for an empty latest scope and `Nothing to review.` for other empty scopes. If attribution is uncertain, report the gap
instead of claiming nothing changed. Still run the compatibility pass. Put the message in `empty`, set
`ready: false`, omit `commit` and leave S/T lists empty. Only blocking compatibility findings may
accompany it. Name their IDs in `compatibility_note`. The renderer omits readiness.
