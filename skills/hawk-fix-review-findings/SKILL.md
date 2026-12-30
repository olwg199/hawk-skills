---
name: hawk-fix-review-findings
description: >-
  Fix local review findings and apply the review's suggested simplifications
  by default. Use only when the user asks to address, fix, or
  remediate supplied review output, or invokes $hawk-fix-review-findings. Do not
  auto-use for general bug fixes, feature work, test suggestions, or a new code
  review.
---

# Hawk Fix Review Findings

The supplied report sets the scope. The user's original goal and the project's contracts decide which items need repair.

**You MUST NOT:**

- commit, push, post remote comments, or start or rerun a review unless explicitly asked: a human reviews the fixes
  first;
- write new tests or implement test suggestions (`T#`);
- weaken assertions, delete checks or change an expectation just to make a failing test pass;
- revert another session's work.

## First step: open the rules

Once the report is loaded and before the first edit or question, you MUST open every file whose row applies, all in one
step. You MUST do this for the smallest fix too.

| The batch includes | You MUST open and follow |
|---|---|
| Code or a test to change, even one line | [clear-code rules](references/code-clarity.md) |
| Anything to fix: every batch ends with [closing the docs](#close-the-docs) | [doc-writing rules](references/doc-writing.md) |
| A question to the user or an unclear request; not otherwise | [report and question format](references/report-format.md) |

## Input

Invocation text: $ARGUMENTS

If the invocation text is empty or a literal placeholder, use the entire user request.
Strip the skill name only when it starts the request as a command.
It may hold a review report, finding IDs to prioritize or skip, or instructions for the steps below. If the request is
unclear, follow [unclear requests](references/report-format.md#unclear-requests) before acting.

1. **Run the guide** from the project root: `python3 "$HOME/.hawk-tools/submit-review.py" --guide fix` (`python` on
   Windows). You MUST follow it to load a review by its ID and to submit the final report; this file does not repeat it.
   When the Antigravity sandbox blocks it, retry that single command with `BypassSandbox: true`. If it still cannot run,
   report that and stop, without a substitute report.
2. **Load the report** from the request or the recent chat, even if it holds only simplifications. Ask for it only if it
   is missing.
3. **Read the project rules** before editing: applicable root and directory-local `AGENTS.md`, `AGENTS.override.md`,
   `CLAUDE.md`, the docs instructions they reference, and `CODEX.md` / `GEMINI.md` if present.

## Items

- **Select** all findings (`F#`) and all simplifications (`S#`), nice-to-have leads included. User comments prioritize,
  skip or clarify listed items; they never add unrelated work.
- **Keep the IDs.** If the report has none, assign them in its order and show the mapping before acting on user comments.
- **Track** each item in your working notes, not a file: ID, location, requested outcome and status `active`, `fixed`,
  `skipped`, `blocked` or `verification failed`. Only `fixed` and `skipped` are resolved.

## Scope and decisions

Repair findings with the same proven cause together, one cause at a time.

### 1. Prove the item

- Start at the reported file and line. Read only the code, callers, tests and contracts needed to understand and repair
  it, and more only when that evidence requires it. Do not read the full diff or review the rest.
- Check the reported trigger and consequence against a caller, supported input, test or documented workflow, and against
  the intended guarantee, its accepted limits and who relies on it. For docs, check the current text. For a
  simplification, check that it removes unnecessary complexity and keeps the required behavior.
- You MUST skip an item that is stale, duplicate, resolved, unproven, reproducible only outside the intended scope or an
  accepted limitation, with the reason in one line. You MUST NOT bring it back as a suggestion or another repair round.
- You MUST keep required protections and fix demonstrated regressions, including rare failures of an actual security
  boundary.

### 2. Settle consequential choices first

Before editing any file, look through all active items for a breaking API or data-contract change, a migration, a
permission change or an unresolved product-behavior choice. If there is one, you MUST ask with concrete options in the
shape of [Questions](references/report-format.md#questions) and edit nothing until the user answers.

### 3. Find the cause

- Before editing, write the cause in one line: the wrong rule or assumption, not the symptom at the reported line.
- Search once for the same cause, by its pattern, in the finding's file and the files that repeat the same rule or text,
  without reading the whole area.
- Repair a match only when it passes [step 1](#1-prove-the-item) too. A match outside the files you may edit (owned paths
  when delegated) is a suggestion.
- Repair a generated or packaged copy in its source.

### 4. Choose the repair

- Fix the cause with the clearest safe patch that fits the risk and the project's complexity, not necessarily the
  reviewer's or the shortest one. A lightweight hook does not need a general parser.
- **Stop and rethink** when a fix needs an exception, grows, adds a flag or parameter, conflicts with another fix,
  revisits an earlier repair or causes a regression. Name the cause, then compare patching the symptom with a fix at the
  source or a simpler design that keeps the required behavior. Ignore variants without evidence of a remaining failure.
- If the choice between remedies changes the intended behavior, undo only this item's edits, mark it `blocked` with the
  options and continue.
- Follow the [clear-code rules](references/code-clarity.md). When several real failures need the same outcome, repair
  them at the project's existing error boundary.
- You MUST keep logging, cleanup, state restoration and user-facing error behavior. You MUST NOT add unrelated refactors,
  cleanups or behavior changes. Split a large file only along the responsibilities the finding exposes.

### Knowledge and agent compatibility items

- These are repair items too: correct the wrong text, link or import in place, within the supplied scope.
- You MUST NOT demote a critical rule: essential rules stay in `AGENTS.md`, which `CLAUDE.md` really imports, and detailed
  area guidance in linked docs.
- A finding that only reports a missing `CODEX.md` or `GEMINI.md` is not a repair item.
- Migrate records only when the user asked; otherwise report the incomplete migration with an explicit action.

## Delegation

- Work alone if the user asks. Otherwise prefer a capable lower-cost editor for even one independent F or S when the
  cause is confirmed, the edit is low risk, the outcome is clear and the handoff saves work. Do not assume a
  host-specific agent API or model name.
- The coordinator decides scope, makes sensitive changes and ambiguous repairs, and alone edits shared docs and
  instructions, passing their applicable rules with each assignment.
- After [step 2](#2-settle-consequential-choices-first), delegate up to three independent groups with exclusive paths, or
  bounded evidence gathering to read-only helpers. Only then, before launch, read
  [assignment and integration rules](references/delegation.md).
- Without sub-agents, or when items are coupled, follow the same steps in sequence. Mention this only when missing
  tooling caused it.

## Combined verification

Verify once, after all accepted fixes are integrated, not each delegated patch alone.

1. **Reread each changed hunk:** what input or path does it now break, and does its size fit the item? When a fix changes
   a matcher, a filter, a condition or a rule's wording, you MUST first list what the old version accepted and rejected,
   then check the new version against those cases as well as the reported one. Repair what this finds.
2. **Run the smallest relevant existing checks** once for the batch, as the repository instructions define them. Run a
   full suite only when those instructions or the user require it.
3. **Handle failures** as [failing tests](#failing-tests) says and rerun the affected check after any edit.
4. **Report limits plainly:** a check that is unavailable, fails for an apparent pre-existing reason or cannot cover a
   finding.
5. **Confirm the final diff** contains only the intended fixes, then [close the docs](#close-the-docs). Optional
   observations do not start a new repair cycle.

### Failing tests

You may update an existing test without asking only when you can cite in the report a supplied `F#`/`S#` that targets that
test file, or whose fix intentionally changed the contract or fixed a bug the test pinned.

When a check fails because of this batch, classify the cause before acting:

1. **Production regression** (the fix broke the intended contract): stop and rethink as [step 4](#4-choose-the-repair)
   says, then repair in-scope production code.
2. **Stale contract test** (a supplied item changed the behavior it asserted): update the expectation to match.
3. **Anything else:** the test pins internals (mocks, call order, private helpers, exact phrasing) while the behavior is
   right, it is unclear whether to rewrite or remove it, or you may not update it. You MUST NOT guess or leave it silently
   broken: show the test, the diagnosis and the exact change, and ask in the shape of
   [Questions](references/report-format.md#questions). On yes, apply it and rerun the check before the final report. On
   no, leave the test and report `test unchanged`.

## Close the docs

After verification, the coordinator closes the project docs the fixes settled, as
[after work](references/doc-writing.md#after-work) says: finished work items, answered open questions and facts the
fixes made wrong. Delegated agents never edit docs.

## Output

You MUST submit every final report as the guide from [Input](#input) says, then publish the accepted `report` unchanged,
with its ID and no closing question.

- **`summary`:** for a fixed item the outcome, and the actual cause when it differed from the finding; for a skipped one
  the reason; for a blocked one the decision needed.
- **`suggestions`:** same-cause issues outside the permitted paths.
- **`verification`:** one short line per check.
