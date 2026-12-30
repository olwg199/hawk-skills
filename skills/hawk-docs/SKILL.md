---
name: hawk-docs
description: >-
  Write and update project documentation so it is correct the first time:
  plans, decision logs and registers, area guides, READMEs, rule docs, findings
  docs, and (when explicitly requested) shared agent instructions or legacy
  record migration. Finds the doc that owns the topic, checks every promised
  behavior and cited ID against the code and register, logs decisions in the
  same turn, keeps docs grouped by topic, and self-checks before reporting. Use
  whenever you write or change a project doc, including plain requests such as
  "update the plan", "write the doc for X" or "clean up the docs", even when the
  skill is not named. Also supports `$hawk-docs` and `/hawk-docs`. Do not use
  for routine skill working records under docs/generated/ (a build record or
  build plan is hawk-build's), code or code comments, or reviewing project rules
  (hawk-project-rules-review).
allowed-tools: Bash(python *submit-review.py*), Bash(python3 *submit-review.py*)
---

# Hawk Docs

Write or update project documentation so a full review passes it on the first try.

## First step: open the rules

Before the first edit, question or plan, you MUST open every file whose row applies, all in one step. You MUST do this
for the smallest change too.

| The task includes | You MUST open and follow |
|---|---|
| Any doc to write, change or plan | [doc-writing rules](references/doc-writing.md): every rule this skill enforces |
| Work to finish now: it ends with a report; not while only planning | the output of `python3 "$HOME/.hawk-tools/submit-review.py" --guide report` (`python` on Windows), run through Bash where the host has it, from the project root, as a command of its own |
| A plan to present, a question to the user or an unclear request; not otherwise | [report and question format](references/report-format.md) |

- **Final report:** you MUST submit it as the guide says, then reply with the accepted `report` word for word. When the
  Antigravity sandbox blocks the tool, retry that single command with `BypassSandbox: true`. If it still cannot run,
  write the same fields as the [report format](references/report-format.md) says and name the tool's error.
- **Plans and questions** go to the chat, not through the tool.

## Input

Invocation text: $ARGUMENTS

If the invocation text is empty or a literal placeholder, use the entire user request.
Strip the skill name only when it starts the request as a command.
Use the input and recent chat context to identify the doc or topic and what should change.

## Scope

- **Covers:** project plans, decision logs, area guides, READMEs, rule docs, findings docs, and—only when explicitly
  requested—organizing shared agent instructions or migrating legacy `.codex/` / `.build/` records.
- **Does not cover:** routine edits to skill working records under `docs/generated/<skill>/`, which only their own skill
  edits (build records, build plans and the build index belong to `hawk-build`; only their link targets are repaired
  when a doc they point to moves); code and code comments; reviewing project rules against global rules
  (`hawk-project-rules-review`).
- **Rule files** (`AGENTS.md`, `CLAUDE.md`, instruction docs, agent memory) change only when the user asks for it
  directly, and the wording is shown first ([rule files](references/doc-writing.md#rule-files)).

## Clarify ambiguous requests

Before acting on an unclear request, follow [unclear requests](references/report-format.md#unclear-requests).

## Workflow

Follow [doc-writing rules](references/doc-writing.md) in this order:

1. Find the doc that owns the topic ([before writing](references/doc-writing.md#before-writing)); propose a split when
   the change makes it too big ([grouping docs](references/doc-writing.md#grouping-docs)).
2. Check every promised behavior against the code, including the empty, missing, refused and error cases.
3. Open each decision, row or section before citing it.
4. Put each fact where [where facts live](references/doc-writing.md#where-facts-live) says, and link to it elsewhere.
5. Log decisions in the same turn; a changed decision is a new row that replaces the old one, and `touched --name
   <old ID>` finds the citations to move ([decision logs](references/doc-writing.md#decision-logs)).
6. Delete a project plan once all its work is done and its acceptance checks pass
   ([done plans](references/doc-writing.md#done-plans)). If a record or index under `docs/generated/` links to it
   (`git grep` the plan's file name there), leave it to that skill and report the plan as done.
7. Read every doc you change as a whole and fix what [self-check](references/doc-writing.md#self-check-before-reporting)
   says; run `dupes` and `check` on it and the docs it links to. When the docs record finished work or a
   decision, also run `open` and `touched` as [after work](references/doc-writing.md#after-work) says and close what
   they settled.
8. **Reader test** for a new doc or a rewritten section that others will act on (skip small edits): give a fresh agent
   with no chat context only the doc and two to four questions its reader must answer from it (what to do, what is
   decided, what is still open). Fix what it answers wrongly or cannot answer by rewriting the unclear text and adding
   only a missing fact, from the doc's text, not from the agent's guesses. Without agents in the host, skip it and say
   so in the report.
9. Submit the final report, as the [first step](#first-step-open-the-rules) says.

## Clean-up mode

Only when the user asks to clean up or organize docs (for a named area, or the whole docs folder when they say so):

1. Read the docs index, the decision logs and the docs in scope; run `doc-tool.py dupes` and `doc-tool.py check` on
   them.
2. Propose a plan in the [plan shape](references/doc-writing.md#plan-shape), one work item per area so each can be
   accepted on its own: repeated text replaced by links, big or mixed docs split into `docs/<area>/` folders, one large
   log split into per-area logs, replaced decisions removed where the log has too many layers, done plans deleted, and
   everything the [core rules](references/doc-writing.md#core-rules) forbid fixed.
3. Change nothing until the user picks "Apply". Then use `move`, `extract` and `drop` with `--apply`, finish the text
   by hand, run `check` on the same docs, and report the `+added/−removed` lines of each doc.

Outside this mode, existing docs and logs are never reorganized.

## Instruction layout and record migration

Only when the user explicitly requests organizing shared agent instructions (`AGENTS.md`, `CLAUDE.md`,
`docs/working-with-agents.md`) or migrating legacy `.codex/` / `.build/` records into `docs/generated/<skill>/`, read
and follow [instruction layout and migration](references/migration.md). Ordinary doc requests never trigger migration.

## Doc tool

`scripts/doc-tool.py` in this skill's folder (Python 3, standard library only). Run it from the project root with
`python3` (`python` on Windows), calling it by this skill folder's path. Pass docs and folders explicitly. In folders,
`check`, `move` and `extract` include skill records under `generated/` but only check or repair their links; `dupes`
and `drop` skip them, so records keep old IDs as history. A command only sees the docs it is given, so `move`, `extract`, `drop` and `check` always get every place
that can link into `docs/`: the `docs` folder plus the root Markdown files (`AGENTS.md`, `CLAUDE.md`, `README.md` and any
other `.md` at the root). Commands that change files only preview unless `--apply` is given, and keep each file's line
endings.

| Command | Does |
|---|---|
| `check [--register LOGS --pattern ID] DOCS` | Lists cited decision IDs with no row (a row's ID is the first ID on it) and links or anchors that do not resolve, including wrong letter case |
| `dupes DOCS` | Lists sentences and list items repeated across docs, with `path:line` |
| `move SRC DST DOCS` | Moves a doc and rewrites every link to it in DOCS |
| `extract SRC ANCHOR DST DOCS` | Moves the section under a heading into DST and repoints links to its anchors |
| `drop ID --register LOGS --pattern ID DOCS` | Deletes the decision row, removes plain `(ID)` citations, lists the rest to rewrite |
| `open DOCS` | Lists items under Open, Open questions, Open decisions or Open work headings, and work items or Status cells not `done` or `excluded` |
| `touched [--include-open] [--base REV] [--name ID] DOCS` | Lists doc lines that mention files changed since REV (default `HEAD`, untracked included) or the given IDs and names. `--include-open` prints the full `open` results first. |

`--pattern` lists the project's own prefixes, for example `"(?:REVIEW|BILLING)-\d+"`; a generic pattern such as
`[A-Z]+-\d+` also catches words like UTF-8. Exit code 0 means done or nothing found, 1 problems or repeats found, 2 a
usage or read error; `open` and `touched` only list places and exit 0. The tool cannot judge whether a cited ID is the right one: step 3 stays a manual check.
