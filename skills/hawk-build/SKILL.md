---
name: hawk-build
description: >-
  Plan and carry out substantial development work: research, an approved plan,
  implementation, verification and a build record. Start it without being asked
  by name when the user wants to plan or build a new feature or a change that
  spans several parts of the project, affects stored data, an API, security or
  architecture, or needs investigation before the fix is known, and when
  continuing or finishing an existing build record or plan. Do not start it for
  small clear edits (a one-place fix, wording, styling, a config value, a tweak
  to finished work), even when phrased as "fix" or "build": just make them. Not
  for explanations, reviews or documentation-only requests (hawk-docs covers
  those). `$hawk-build` or `/hawk-build` always starts it, also for a small
  change.
---

# Hawk Build

Invocation text: $ARGUMENTS

If the invocation text is empty or a literal placeholder, use the entire user request.
Strip the skill name only when it starts the request as a command.
Use the input and recent chat context to identify the task to build, fix, investigate, or resume.

Maintain a durable outcome for each task, proportional to its uncertainty and consequences. The coordinator alone edits records and project memory. Never store secrets, raw tool output, transcripts, or private reasoning there. User instructions and existing authorization take precedence. Never commit automatically.

For fixes, use the existing outcome summary to capture the symptom, confirmed cause, change, and behavior to preserve where relevant; keep verification in its existing field. Resume unfinished work under its existing ID. A new change after completion gets a new ID linking to the prior record or index entry, carrying forward only still-relevant constraints.

## First step: open the rules

Before the first edit, question or plan, open every file whose row applies, all in one step. Do this for the smallest
change too.

| The task includes | Open and follow |
|---|---|
| Anything at all: every task ends with a report | [report and question format](references/report-format.md) |
| Code to write or change now, even one line; not while only planning | [clear-code rules](references/code-clarity.md) |
| A build record, plan, knowledge note, history entry or project doc | [doc-writing rules](references/doc-writing.md) |
| The [full lifecycle](#full-lifecycle) or a record to resume | [full-build planning and execution](references/plan-format.md) |

- **Reports:** every progress report, plan presentation, question and final report follows the report format. Approval
  requests that a plan's gates require stay, and are asked in that shape.
- **Docs:** this skill's record formats and locations decide which sections a record has and where it lives; the doc-writing
  rules decide how they are written.
- **Closing the docs:** when a build completes or pauses, close the project docs it settled as
  [after work](references/doc-writing.md#after-work) says, before the report.

## Shared storage and instructions

Start both paths by reading applicable root and directory-local `AGENTS.md`,
`AGENTS.override.md`, `CLAUDE.md`, and their referenced docs rules. Read `CODEX.md`
and `GEMINI.md` only if present; never create or require them. Before delegation,
pass the rules governing each owned path explicitly. The coordinator alone
maintains shared instruction files and records. On either path, use [delegation and model routing](references/delegation.md)
when a bounded lookup, comparison or isolated implementation is worth delegating or a model choice is needed.

Keep records and legacy counterparts as [legacy records](references/agent-instruction-layout.md#legacy-records-in-normal-work)
says. For Build, check legacy `.codex/hawk-build.md` and its linked notes before treating needed knowledge as missing,
and `.build/index.md` with its records for a history question or resume; keep working links between the active index
and its records, including a canonical full record referenced by a legacy index.

## Status ownership and resume

Keep one owner for working status: an existing project plan with build steps
(such as a **Build order** table), otherwise the full record's **Work items** or
lightweight index entry. Link to the owner instead of copying its statuses.
When a project plan takes over existing work, close the record as `history`,
preserve its decisions and evidence, and point its history index entry at the
plan. Closing as history does not mean unfinished work is complete.

Use fixed work-item words: `needs details`, `needs decision`, `waiting approval`,
`approved`, `in progress`, `done`, or `excluded`. Record lifecycle words are
`research`, `planning`, `in progress`, `blocked`, `complete`, or `history`;
lightweight entries use `in progress`, `blocked`, or `complete`. Memory outcomes
use `created`, `updated`, or `unchanged`. Every status includes its date
(`YYYY-MM-DD`); where a check backs it, add the check by the
[check rule](references/doc-writing.md#core-rules), for example
`done — 2026-10-13 — unit tests pass`. In frontmatter, keep the status word and
`updated`. A date is provenance, not proof of freshness: inspect the owner and
relevant current code, verification, and Git on resume and at milestones before
updating status.

Do not record Git status, branch state, commit hashes, or “committed” / “not
committed yet” in records, checkpoints, index entries, or plans. Review establishes
readiness for commit; Git supplies commit history. Preserve existing historical
evidence and formats rather than rewriting unrelated records.

Handoff is the owning record or plan plus this fixed chat prompt:
“Continue the next item of <record or plan path> that is not done.” For a
lightweight entry, identify its stable build ID in the chat alongside the index
path. Never name a step number in a resume prompt or create separate handoff,
prompt, or next-chat files. Follow existing approval gates and dependencies when
selecting the next item. Shared read-first, scope, safety, question, and finish
rules live once in project docs or this skill; task artifacts link to them and
contain only task-specific requirements and constraints.

## Test boundary

A **test artifact** is a test file or case, test-owned fixture, snapshot, golden file, or checked-in coverage baseline or configuration. It excludes production fixtures and generated coverage reports. Do not create new test artifacts or broaden test coverage unless the user directly and explicitly asked for that test work. Never weaken assertions, delete checks, or run snapshot/golden-file rewrite modes without explicit user approval.

You may inspect and run existing tests. When an existing test fails during authorized work, classify the cause before acting:

1. **Production regression** — the change broke intended behavior; repair in-scope production code.
2. **Stale contract test** — the authorized task intentionally changed the required behavior/contract (or fixed a bug the test pinned); update the test expectation to match that contract and note the updated test in the report.
3. **Implementation-coupled or ambiguous test** — observable behavior is right, but the test pins internal details (mocks, call order, private helpers) or it is unclear whether to rewrite or remove it; do not guess—propose the concrete test fix and ask the user in the question shape of [report and question format](references/report-format.md).

## Choose the path

Use the lightweight path when the requested outcome is clear, the change is localized to understood behavior, an established pattern applies, and there is no material interface, persistence, security, or architectural change. Decide from the request and a focused look at the owning code, not a separate discovery exercise. File count alone does not determine the path. Use the full lifecycle for other tasks, an explicit request for a plan/full build record, or an existing full build being resumed.

### Lightweight path

1. **Read** the files the [first step](#first-step-open-the-rules) names, applicable instructions and the owning code. Apply
   the research and context-budget practices below, but load project knowledge only when needed.
2. **Change** what was authorized. Do not request approval again for a clear change the user already authorized. Skip the
   full template, plan approval, work-item statuses, milestone logs, and lifecycle references.
3. **Verify** with focused checks plus the required repository checks.
4. **Log** one short entry in the resolved active history index (default `docs/generated/hawk-build/builds/index.md`), updating
   the task's entry if it has one:
   - **Contents:** a stable lowercase build ID, date/title, status, request/outcome, changed paths, verification, and
     unresolved issue or `none`, with useful keywords in the title or outcome.
   - **Skip it** for trivial edits that do not change behavior, contracts, or architecture (such as typos, minor copy, or
     small local formatting/wiring fixes).
   - **Snapshot:** write it in the past tense as of that date; once `complete`, it is never edited for later changes
     ([build history](references/knowledge.md#build-history-index)).
   - **One place:** the entry is the lightweight build record and history summary; no separate build file or self-link is
     needed. If a project plan already owns status, link to it and keep only the outcome and dated verification here.
   - **Pausing before completion:** when no project plan owns status, give the entry a dated `in progress` or `blocked`
     status. Resume with the fixed prompt above; read the owner and verify relevant current state.
5. **Close the project docs** the change settled, as [the first step](#first-step-open-the-rules) says.
6. **Report** outcome, verification, unresolved issues, the index path (if written) and always a `Docs:` line, even when it
   is `Docs: nothing to update`; no full-lifecycle status fields.

Escalate when a concrete uncertainty or risk invalidates the lightweight criteria, or durable design knowledge needs to change or be corrected. Preserve completed changes and verification in a full build record under the same ID, replace the index entry with a pointer, and plan the remaining work before proceeding with it. Do not redo settled research or treat completed work as awaiting retroactive approval. A routine fixable verification failure alone does not require escalation; an unexplained failure that changes the approach may.

### Full lifecycle

For a full build, read [full-build planning and execution](references/plan-format.md) before starting or resuming work. It owns the record structure, approval rules, implementation guidance, and checkpoints. Keep one task record, linking an existing owning plan instead of duplicating its working status; load other references only at their stated triggers:

- [Project knowledge and history](references/knowledge.md): when planning or completing knowledge maintenance, maintaining the full-build history index, or resolving note freshness.
- [Git and finalization](references/finalization.md): when finalizing a full build or preparing a user-authorized related commit.

Do not reread unchanged references already in context. Lightweight builds use the shared rules and research practices here, plus the commit guidance when a commit is authorized.

## Research and context budget

Default to narrow research. Read applicable repository instructions and search relevant entries in `docs/generated/hawk-build/project.md`, the project-knowledge index. Load a linked design note only when it helps resolve this task, then inspect the current owning code and nearest relevant verification. Notes explain architecture; current source establishes the behavior being changed. Missing knowledge is not a reason to scan the repository or initialize every category.

Stop once change location, approach, and verification are supported. After roughly 3–5 targeted reads, reassess whether those questions are answered; this is a checkpoint, not a hard cap. Before expanding research, name the unresolved question that could change the plan and the next focused lookup. Inspect contracts, configuration, callers, or a comparable implementation only when needed to answer it. Research external documentation when it materially reduces uncertainty; retain each URL with one line on what it settles. Do not collect evidence merely to fill record fields.

Consult build history only for a specific question about a prior decision or regression that current code and design notes do not answer. Search the resolved active history index (default `docs/generated/hawk-build/builds/index.md`) by concepts, keywords, symbols, and paths; open a matching full build only when its summary is insufficient. These are optional retrieval steps, not a checklist to exhaust.

Use targeted searches and bounded source sections instead of whole-file dumps. Narrow excessive search results before loading them; broaden reads when surrounding control flow or contracts matter. Record checks by the [check rule](references/doc-writing.md#core-rules); a failure excerpt belongs only in the chat report. Keep needed large logs in temporary artifacts outside the record, without secrets. Start with focused verification, broaden for evidenced risk or repository requirements, and do not rerun successful checks without changed code or evidence that justifies it.
