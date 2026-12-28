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

A pre-commit review that changes nothing. The main agent reviews its own areas, verifies each delegated candidate
against the evidence and makes every final decision: filtering, severity, compatibility status, readiness. A defect
noticed while verifying goes through the same gate.

**Never:**

- edit files (the submission JSON outside the project is the only write), write tests, stage, unstage or stash changes,
  or post GitHub comments;
- run builds, typechecks or tests, unless the user explicitly asks for verification.

**Commands:** run the tools named here from the project root, each as a command of its own, never joined to `cd` or
another command; submit as the printed guide shows for your host. In Claude Code run `git` the same way, without `;`,
`&&` or a loop, because its command check refuses joined commands, and read files with the file-reading tool, not `cat`.
The examples say `python3`; on Windows use `python`.

## First step: get the review rules

Start every review, including small, solo and repeat ones, with this command, before any `git` command or project file:

```bash
python3 "$HOME/.hawk-tools/submit-review.py" --start
```

It prints the [shared review core](references/review-core.md) (lenses, defect criteria, priorities, inline comments),
[phases and routing](references/workflow.md), [adjudication](references/adjudication.md) (the final finding gate,
simplification leads, test suggestions), the [report format](references/submit-review.md) and a start number. Follow
those rules; this file does not repeat them. If the output is cut, read the rest from the paths it names. The review is
accepted only with that number.

Read any other reference only when a step calls for it; a clear solo review needs neither `delegation.md` nor
`report-format.md`. Group independent reads in one step once their scope is known, and never preload files for a later
decision. Before acting on an unclear request, follow
[unclear requests](references/report-format.md#unclear-requests). If a decision blocks the review, ask as
[Questions](references/report-format.md#questions) says.

## Invocation focus

Invocation text: $ARGUMENTS

If the invocation text is empty or a literal placeholder, use the entire user request.
Strip the skill name only when it starts the request as a command.

- **Default:** only uncommitted edits attributable to this chat, including earlier turns and fixes. `fresh` means the
  same. When attribution is unclear, report the gap; never widen the scope.
- **All or full:** the whole uncommitted change set, only when the word describes the review scope ("review all
  uncommitted changes"), not in passing ("check all error paths").
- **Staged:** the index plus eligible untracked files the user names.
- **Only the latest changes:** this chat's remaining edits since its previous review, or the default on a first review.
- **Paths:** explicit "only", "just" or "limit to" with paths or globs narrows any scope above to them.
- **Directives:** follow single-agent or sub-agent requests, "no questions", explicit verification commands and named
  untracked files to include.
- **Focus notes:** concerns every reviewer emphasizes (default "general review"). Still report serious issues outside
  the focus.

An edit outside the scope appears only on the Not reviewed line, with a note when it will go into the same commit.
Never diagnose it, rate it, suggest a fix or a test for it, or make it a finding, even when it looks wrong.

Carry the original goal, intended limits and project constraints into every assignment.

## Host behavior and researcher models

**Measure the eligible diff**, untracked files included:

```bash
python3 "$HOME/.hawk-tools/diff-size.py" --max-files 10 --max-lines 300 [--staged] -- <eligible paths>
```

Omit the paths only when the whole worktree is reviewed with nothing skipped. If the script cannot run, count with
`git diff --shortstat` plus the eligible untracked files and their lines.

Plan coverage by size and risk. Inspect affected access checks, input reaching queries, commands or paths, secrets,
payments, schema and data changes. Neither size nor domain alone is a reason to delegate.

**Who reviews**, on every host:

- **Main agent, by default:** straightforward changes, including financial and security checks.
- **Parallel researchers:** substantial independent work, when delegating saves time or context after handoff and
  verification.
- **Independent expert, always, however small the diff:**
  - a migration that converts stored data in several statements, and other complex migrations;
  - a complex change spanning systems, such as a contract change across producers and consumers.
- **Independent expert, otherwise and for follow-ups:** only when potential harm is serious and verification is
  genuinely difficult. Inspect the code and contract first, then name both the harm and the complexity.

Group related risks in one expert assignment. The expert traces the end-to-end contract, including recovery after an
interruption where applicable. Every reviewer starts with fresh context and a compact assignment, without chat history
or a fork.

A user's single-agent or sub-agent request overrides this. If delegation is unavailable, review alone and say so once.
Only when delegating, read [model selection and assignments](references/delegation.md) before launch.

### Repeat reviews

Before loading diffs or file contents, list the earlier assignments from this chat, including reviews the user
describes or quotes. A solo review counts as one assignment. Without that history, review the entire selected scope.

- **Skip** an assignment only if its last two reviews found nothing and none of its files changed since. List it under
  Not re-reviewed. If uncertain, rerun it.
- **Rerun** every other assignment in full, measuring and routing only those. If none remain, go straight to
  compatibility.
- **Keep skipped areas** out of code diffs, searches, bulk reads and researcher context. To check a suspected defect in
  an active assignment, first name the claim and the evidence needed, then read only that part of the skipped code. This
  does not reopen the assignment.

## Knowledge and agent compatibility pass

Always check the whole eligible change, including the affected docs and instructions of skipped assignments. Of skipped
code, read only the sections a specific compatibility claim needs.

Choose the path from the eligible change and the applicable project instructions **before** opening
`knowledge-compatibility.md` or `agent-instruction-layout.md`. The choice affects only documentation and setup checks:
code, tests and affected callers are always reviewed with the same criteria.

- **Fast path:** implementation and test changes alone, or an empty diff without an explicit docs or setup target. Check
  the applicable startup instructions (`AGENTS.md` under 24 KB, a working `CLAUDE.md` `@AGENTS.md` import) and stop;
  open neither reference. A new internal helper and its tests alone are not a public contract.
- **Full pass:** affected docs or knowledge, instructions, scripts or commands, placement, migrations, public behavior
  or contracts, explicit docs or setup targets, or genuine uncertainty. Follow the
  [full compatibility checks](references/knowledge-compatibility.md). Switch to it if evidence emerges during the
  review, even when only code changed.

The main agent owns this pass unless one researcher is assigned to it; only the owner of a full pass loads the
references. The main agent checks coverage, verifies candidates, resolves gaps without repeating the pass and decides
the status: `passed`, `blocked` (a known defect) or `not verified` (a material unresolved evidence gap within the
scope). The last two prevent readiness.

## Output

Submit every final review with `submit-review.py --start-number <number>` as the printed report format describes, then
publish the accepted report with its [inline comments](references/review-core.md) and no closing question. The tool
renders the finding blocks.

- State the actual scope, the concrete security impact, and whether harm is observed or only possible.
- For keyboard changes, check that the active input stays visible and the form action stays visible and usable with the
  keyboard open.
- For an empty scope, still run the compatibility pass and give one message:
  - chat scope: `No uncommitted changes from this chat.`
  - latest scope: `Nothing changed since the previous review.`
  - other scopes: `Nothing to review.`
  - uncertain attribution: report the gap instead of claiming nothing changed.
