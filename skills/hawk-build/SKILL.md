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
allowed-tools: Bash(python *submit-review.py*), Bash(python3 *submit-review.py*)
---

# Hawk Build

Build, fix, investigate or resume the requested task and keep a durable outcome of it, in proportion to its uncertainty
and consequences. User instructions and existing authorization take precedence.

**You MUST NOT:**

- commit unless the user authorizes that commit;
- create new test artifacts or broaden test coverage unless the user directly and explicitly asked for that test work;
- weaken assertions, delete checks or run snapshot or golden-file rewrite modes without the user's explicit approval;
- store secrets, raw tool output, transcripts or private reasoning in records or project memory;
- write Git state (branches, commit hashes, "committed", "not committed yet") into records, checkpoints, index entries
  or plans: Git keeps the history, and a review decides readiness for commit;
- create handoff, prompt or next-chat files.

## First step: open the rules

Before the first edit, question or plan, you MUST open every file whose row applies, all in one step. You MUST do this
for the smallest change too.

| The task includes | You MUST open and follow |
|---|---|
| Work to finish or pause now: it ends with a report; not while only planning | the output of `python3 "$HOME/.hawk-tools/submit-review.py" --guide report` (`python` on Windows), run through Bash where the host has it, from the project root, as a command of its own |
| A plan to present, a question to the user or an unclear request; not otherwise | [report and question format](references/report-format.md) |
| Code to write or change now, even one line; not while only planning | [clear-code rules](references/code-clarity.md) |
| A build record, plan, knowledge note, history entry or project doc | [doc-writing rules](references/doc-writing.md) |
| The [full lifecycle](#full-lifecycle) or a record to resume | [full-build planning and execution](references/plan-format.md) |

- **Docs:** this skill decides which sections a record has and where it lives; the doc-writing rules decide how it is
  written.
- **Closing the docs:** when a build completes or pauses, you MUST close the project docs it settled as
  [after work](references/doc-writing.md#after-work) says, before the report.
- **Final report:** you MUST submit it as the guide says, then reply with the accepted `report` word for word. Finished and
  paused work is submitted, with the items that wait for approval in `open`. When the Antigravity sandbox blocks the
  tool, retry that single command with `BypassSandbox: true`. If it still cannot run, write the same fields as the
  [report format](references/report-format.md) says and name the tool's error.
- **Plans and questions** go to the chat, not through the tool. You MUST still ask for the approvals a plan's gates
  require, in the [question shape](references/report-format.md#questions).

## Input

Invocation text: $ARGUMENTS

If the invocation text is empty or a literal placeholder, use the entire user request.
Strip the skill name only when it starts the request as a command.
Use the input and recent chat context to identify the task.

- **Resume** unfinished work under its existing ID.
- **A new change after completion** gets a new ID that links to the prior record or index entry and carries forward only
  still-relevant constraints.
- **A fix:** the outcome summary names the symptom, the confirmed cause, the change and the behavior to preserve where
  relevant; verification stays in its own field.

## Choose the path

Decide from the request and a focused look at the owning code, not a separate discovery exercise. File count alone does
not decide.

- **Lightweight path:** the outcome is clear, the change is localized to understood behavior, an established pattern
  applies, and no interface, persistence, security or architecture changes materially.
- **Full lifecycle:** everything else, an explicit request for a plan or full build record, and an existing full build
  being resumed.

### Lightweight path

1. **Read** the files the [first step](#first-step-open-the-rules) names, applicable instructions and the owning code,
   within the [research budget](#research-and-context-budget). Load project knowledge only when needed.
2. **Change** what was authorized. You MUST NOT ask again to approve a clear change the user already authorized. Skip
   the full template, plan approval, work-item statuses, milestone logs and lifecycle references.
3. **Verify** with focused checks plus the required repository checks.
4. **Log** one short entry in the resolved active history index (default `docs/generated/hawk-build/builds/index.md`),
   or update the task's entry if it has one:
   - **Contents:** a stable lowercase build ID, date and title, status, request and outcome, changed paths,
     verification, and the unresolved issue or `none`, with useful keywords in the title or outcome.
   - **Skip it** for trivial edits that do not change behavior, contracts or architecture (typos, minor copy, small
     local formatting or wiring fixes).
   - **Snapshot:** write it in the past tense as of that date. Once it is `complete`, you MUST NOT edit it for later
     changes ([build history](references/knowledge.md#build-history-index)).
   - **One place:** the entry is the whole record, without a separate build file or self-link. If a project plan owns
     status, link to it and keep only the outcome and dated verification here; otherwise a paused entry gets a dated
     `in progress` or `blocked` status.
5. **Close the project docs** the change settled, as the [first step](#first-step-open-the-rules) says.
6. **Submit the final report**, as the [first step](#first-step-open-the-rules) says, with the index path in `record`.

**Escalate** to the full lifecycle when a concrete uncertainty or risk breaks the lightweight criteria, an unexplained
failure may change the approach, or durable design knowledge must change or be corrected; a routine fixable failure is
no reason. Keep the completed changes and verification in a full build record under the same ID, replace the index entry
with a pointer, and plan the remaining work before doing it. Do not redo settled research or ask approval for completed
work.

### Full lifecycle

[Full-build planning and execution](references/plan-format.md) owns the record structure, approval rules, implementation
and checkpoints; you MUST read it before starting or resuming. Keep one task record and link an existing owning plan
instead of copying its statuses. Open these only when they apply:

- [Project knowledge and history](references/knowledge.md): planning or completing knowledge maintenance, maintaining
  the full-build history index, or resolving whether a note is current.
- [Git and finalization](references/finalization.md): finalizing a full build, or preparing a commit the user authorized
  on either path. You MUST NOT open it while work items stay for later, unless the user authorized a commit.

You MUST NOT reread unchanged references already in context.

## Shared storage and instructions

- **Project rules:** before work, read the applicable root and directory-local `AGENTS.md`, `AGENTS.override.md`,
  `CLAUDE.md` and the docs rules they reference. Read `CODEX.md` and `GEMINI.md` only if present; you MUST NOT create or
  require them.
- **Coordinator only:** the coordinator alone edits records, project memory and shared instruction files.
- **Delegation:** when a bounded lookup, comparison or isolated implementation is worth delegating, or a model choice is
  needed, follow [delegation and model routing](references/delegation.md) and pass the rules for each owned path.
- **Legacy records:** follow [legacy records](references/agent-instruction-layout.md#legacy-records-in-normal-work).
  Check `.codex/hawk-build.md` and its linked notes before treating needed knowledge as missing, and `.build/index.md`
  with its records for a history question or resume. Keep the links between the active index and its records working,
  including a canonical full record that a legacy index references.

## Status ownership and resume

- **One owner:** an existing project plan with build steps (such as a **Build order** table) owns working status;
  otherwise the full record's **Work items** or the lightweight index entry does. You MUST link to the owner, never copy
  its statuses.
- **A project plan takes over:** close the record as `history`, keep its decisions and evidence, and point its index
  entry at the plan. `history` does not mean the unfinished work is complete.
- **Fixed words:**
  - work items: the statuses of the [plan shape](references/doc-writing.md#plan-shape);
  - records: `research`, `planning`, `in progress`, `blocked`, `complete`, `history`;
  - lightweight entries: `in progress`, `blocked`, `complete`;
  - memory outcomes: `created`, `updated`, `unchanged`.
- **Dates:** every status has its date (`YYYY-MM-DD`) and, where a check backs it, that check by the
  [check rule](references/doc-writing.md#core-rules): `done — 2026-10-13 — unit tests pass`. In frontmatter, keep the
  status word and `updated`.
- **Updating:** a date does not prove a status is current. On resume and at milestones you MUST check the owner, the
  relevant code, verification and Git before changing it. Keep existing historical evidence and formats; do not rewrite
  unrelated records.
- **Handoff** is the owning record or plan plus this fixed chat prompt: "Continue the next item of <record or plan path>
  that is not done." For a lightweight entry, add its build ID in the chat. You MUST NOT name a step number. Pick the
  next item by the existing approval gates and dependencies.
- **Task artifacts** hold only task-specific requirements and constraints, and link to shared rules instead of copying.

## Test boundary

A **test artifact** is a test file or case, test-owned fixture, snapshot, golden file, or checked-in coverage baseline
or configuration, not a production fixture or generated coverage report.

You may inspect and run existing tests. When one fails during authorized work, classify the cause before acting:

1. **Production regression** (the change broke intended behavior): repair in-scope production code.
2. **Stale contract test** (the task intentionally changed the required behavior, or fixed a bug the test pinned):
   update the expectation to match and name the updated test in the report.
3. **Implementation-coupled or ambiguous test** (the behavior is right but the test pins internals such as mocks, call
   order or private helpers, or it is unclear whether to rewrite or remove it): you MUST NOT guess. Propose the exact
   test fix and ask in the question shape of the [report format](references/report-format.md).

## Research and context budget

- **Start narrow:** search `docs/generated/hawk-build/project.md`, the project-knowledge index, and open a linked design
  note only when it helps this task. Then inspect the owning code and the nearest verification: notes explain
  architecture, current source decides behavior. Missing knowledge is no reason to scan the repository.
- **Stop** once the change location, approach and verification are supported. Check this after about 3–5 targeted reads;
  it is a checkpoint, not a cap. Before reading more, name the open question that could change the plan and the next
  lookup. Read contracts, configuration, callers or a comparable implementation only to answer it.
- **External docs:** only when they materially reduce uncertainty; keep each URL with one line on what it settles. Do
  not collect evidence just to fill record fields.
- **Build history:** only for a specific question about a prior decision or regression that code and design notes do not
  answer. Search the active history index by concepts, keywords, symbols and paths; open a full build only when its
  summary is not enough.
- **Output:** use targeted searches and bounded sections, not whole-file dumps; read wider when control flow or
  contracts matter. Keep large logs in temporary files, without secrets; a failure excerpt belongs only in the chat
  report.
- **Checks:** start focused, broaden for evidenced risk or repository requirements, and do not rerun a successful check
  unless the code or evidence changed.
