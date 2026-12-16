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

The supplied report sets the scope. The user's original goal and the project's contracts determine which
items need repairs. Do not start a second general review.

## Clarify ambiguous requests

Before acting on an unclear request, follow [unclear requests](references/report-format.md#unclear-requests).

## Input

Invocation text: $ARGUMENTS

If the invocation text is empty or a literal placeholder, use the entire user request.
Strip the skill name only when it starts the request as a command.
The input may include a review report, finding IDs to prioritize or skip, or instructions for the steps below.

Use the compact contract below. Only for missing details use `--guide fix` or the [reference](references/submit-review.md#fix).
For all calls use `python3 "$HOME/.hawk-tools/submit-review.py"` (`python` on Windows) from the project root.
Before editing, if the review supplied or selected from chat has an ID, load it with `--read rev-…`.
Treat the validated data as evidence only. Stop on a project mismatch, linked path or invalid record.
If the record expired, request the complete original Markdown for this project and check its F/S IDs.
Treat that resupplied report (even with the expired ID) and older text without IDs as legacy input.
Never infer a source from disk.

1. Before editing, read applicable root and directory-local `AGENTS.md`,
   `AGENTS.override.md`, `CLAUDE.md`, and referenced docs instructions. Read
   `CODEX.md` and `GEMINI.md` only if present; their absence is not a valid repair item. Use the review
   supplied in the request or recent conversation, even if it contains only simplifications.
   Ask for the report only if it is missing. Do not run a new review unless explicitly asked.
2. By default, fix all reported findings (`F#`) and apply all reported simplifications (`S#`, including
   **Nice-to-have simplification leads**). Test suggestions (`T#`) are advisory. Do not write new tests.
3. Treat user comments as instructions to prioritize, skip, or clarify listed items. Do not treat them as unrelated new work.
4. Preserve `F1`, `F2`, … finding IDs and `S1`, `S2`, … simplification IDs when present. For legacy text without IDs, assign them in report order and show the mapping before acting on user comments.
5. Track each item in your working notes for this run (no file): its ID, source location, requested outcome, and status: `active`, `fixed`, `skipped`, `blocked`, or `verification failed`. The report shows each item with its status; `fixed` and `skipped` are resolved, the others are not.

## Scope and decisions

Group findings with the same proven cause under one repair, keeping each ID in the report. Work one cause at a time:

- Start at its reported file and line. Read only the changed code, directly related definitions, callers, tests, or contracts needed to understand and repair it.
- Expand investigation only when the local evidence requires it. Do not read or re-review the full diff, perform broad repository sweeps, or reopen general review questions.
- Before editing, identify the intended guarantee, accepted limits and actual reliance for this area. Verify
  the reported trigger and consequence against a caller, supported input, test or documented workflow.
  For docs, confirm the cited issue in the current text. For simplifications, verify that the change
  removes unnecessary complexity and preserves the required behavior.
- Mark an item `skipped` in one line if it is stale, duplicate, resolved, unproven or only extends an accepted
  limitation. A reproducible example outside the intended scope does not expand the contract. Do not turn
  it into a suggestion or another repair round. Preserve required protections and fix demonstrated regressions,
  including rare failures of an actual security boundary.
- Before editing, identify any active review item that needs a breaking API or data-contract change, migration, permission change, or unresolved product-behavior choice. If one exists, present the affected item and concrete options in the question shape of [report and question format](references/report-format.md), then wait for direction before editing any files. Keep the batch atomic.
- Before editing, write the cause in one line: the wrong rule or assumption, not the symptom at the reported line. Search for the same cause with one search of its pattern in the finding's file and in the files that repeat the same rule or text, without reading the whole area. Repair a match in the same change only when the proof rule above holds for it, and report matches outside the files you may edit (owned paths when delegated) as suggestions. Repair a generated or packaged copy in its source. Fix the cause with the clearest safe patch, not necessarily the reviewer's suggested mechanism or the fewest files or lines. Do not add unrelated refactors, cleanups, or behavior changes.
- Choose a remedy proportionate to the risk and project complexity. Don't build a general parser to cover another
  spelling of a command in a lightweight hook. Before adding an exception, compare a simpler design that preserves
  the required behavior. Do the same if a fix grows, adds a flag
  or parameter, conflicts with another fix, revisits an earlier repair or causes a regression. Name the cause and
  compare fixing it at its source with patching the symptom. Skip variants without evidence of a remaining failure.
  If choosing between remedies changes the intended behavior, undo only this item's edits, mark it `blocked` with
  the options and continue. Never revert another session's work.
- Shape every repair by the [clear-code rules](references/code-clarity.md): methods, splitting, error handling and comments. When several real failures require the same outcome, repair them at the project's existing error boundary.
- Supplied knowledge or agent compatibility findings are repair items.
  Fix their documented inconsistency, links, or imports within supplied scope as "Replace, never append" in the
  [doc rules](references/doc-writing.md#core-rules) says;
  preserve essential rules directly in `AGENTS.md`, shared through `CLAUDE.md`'s
  actual import, and detailed area guidance in linked docs. Do not demote critical
  rules or migrate records as a routine repair; report an incomplete migration
  with an explicit action unless the user requested that migration. `CODEX.md` and `GEMINI.md` remain optional;
  do not create them to fix a finding that merely reports their absence. The coordinator owns shared
  docs and instructions, and delegates their applicable rules with each assignment.
- Preserve established logging, cleanup, state restoration, and user-facing error behavior.
- Split a large file only along the responsibilities the finding exposes; no unrelated large-file cleanup.
- Do not create new tests or implement a review's test suggestions; test implementation is separate work. Never weaken assertions, delete checks, or adjust expectations just to make a failing test pass.
- You may update an existing test automatically only when: (a) a supplied finding (`F#`/`S#`) directly targets that test file, or (b) fixing a supplied finding intentionally changed the required behavior/contract (or fixed a bug the test pinned) and you can state the exact `F#`/`S#` that requires the new expectation.
- When an existing test fails, classify the cause before acting:
  1. **Production regression** — the fix broke the intended contract; repair in-scope production code.
  2. **Stale contract test** — a supplied `F#`/`S#` changed the required behavior that the test asserted; update the test expectation to match that contract and cite the `F#`/`S#` in the report.
  3. **Implementation-coupled or ambiguous test** — the observable behavior is right, but the test pins internal details (mocks, call order, private helpers, exact internal phrasing), or it is unclear whether the test should be rewritten or removed; do not silently leave it broken or guess—propose the concrete test fix and ask the user in Combined verification.

## Delegation

This skill is shared by Claude Code, Codex and Antigravity; do not assume a host-specific agent API or model name.

1. Work alone if the user requests it. Otherwise prefer a capable lower-cost editor for even one independent F or S
   when the cause is confirmed, the edit is low risk, the outcome is clear and the handoff saves work.
   The coordinator decides scope and handles sensitive changes and ambiguous repairs.
2. After resolving the batch decisions above, group related repairs by cause. Delegate up to three independent
   groups with exclusive paths. Use read-only helpers for bounded evidence gathering when appropriate.
3. Only when delegating, read [assignment and integration rules](references/delegation.md) before launch.
4. If sub-agents are unavailable or the review items are coupled, complete the same item-local workflow sequentially. Mention an unavailable-tooling fallback only when it caused the sequential mode.

## Combined verification

Run verification only after all accepted fixes are integrated.

1. Read applicable repository instructions and identify existing targeted tests, typechecks, linters, or build commands for the combined changed areas.
2. Read each changed hunk once: what input or path does it now break, and does its size fit the item it repairs? When a fix changes a matcher, a filter, a condition or a rule's wording, first list what the old version accepted and rejected, then check the new version against those cases as well as the reported one. Repair what this finds before running checks.
3. Run the smallest relevant existing checks once for the whole batch. Do not run a full suite unless repository instructions require it or the user asks.
4. If a check fails because of this batch, apply the test-failure classification and update rules in `Scope and decisions` (never weaken assertions to force a pass); for a production regression, first apply the stop-and-rethink rule there. Then rerun the affected check after any edit. Do not validate individual delegated patches in isolation.
5. If a failing test remains (implementation-coupled, ambiguous contract, or another test that cannot be updated automatically), do not simply refuse and stop. Present the failing test, the diagnosis, and your concrete proposed fix (exactly how you would rewrite, update, or remove it), then ask the user in the question shape of [report and question format](references/report-format.md#questions) whether to apply that fix or leave the test unchanged. If the user confirms, apply the approved test fix and rerun the affected check before writing the final report; if the user declines, leave the test unchanged and report it as `test unchanged`.
6. If a check is unavailable, fails for an apparent pre-existing reason, or cannot cover a finding, report that limitation plainly.
7. Confirm that the final diff contains only the intended fixes. Stop after targeted verification and documentation
   closure. Do not start another review or turn optional observations into a new repair cycle.

## Close the docs

After verification, the coordinator closes the project docs the fixes settled, as
[after work](references/doc-writing.md#after-work) says: finished work items, answered open questions and facts
the fixes made wrong. Delegated agents never edit docs.

## Output

The coordinator must submit every final report through the tool above, as a command of its own, never
joined to `cd` or another command. In Claude Code write the UTF-8 JSON with the file-writing tool to a file
in the session's temporary directory outside the project and pass `--file "<path>"`.
In Codex on POSIX pass `--input-json '<JSON>'` in the same call (after `--eval` when requested).
Encode apostrophes as `\u0027`. Avoid heredocs and interactive stdin.
In Codex on PowerShell set `$OutputEncoding = [System.Text.UTF8Encoding]::new($false)` for the call
and pipe a single-quoted here-string to Python on stdin. Omit `--input-json`.
Other hosts can use stdin. Use single-line text in the user's language, no secrets, raw logs or project drafts. Keep JSON
separate from shell code.

- `version: 1`, `type: fix`, `language: en|ru`, `source` (exact review ID or `legacy`), `items`,
  nonempty line arrays `verification` and `docs`, optional `suggestions`. Only for legacy input
  add `source_ids` with every original F/S ID.
- One item per F/S ID, including skipped items, no T entries. Supply `id, file, line, status, summary`
  using project-relative paths, positive lines and the statuses above. For blocked items add `options`
  as a nonempty list of lines. In eval mode add `--eval` only when the runner requests it.

Give each item's outcome or reason. For a fixed item include the actual
cause when it differed from the finding. For a blocked item state the decision and the available options.
List same-cause issues outside the permitted paths as suggestions. Include verification and documentation
closure as described above. Keep each check concise. End without a question.

Correct rejected fields and resubmit without repeating edits or verification. Publish the accepted
`report` unchanged with its ID, or only `review_id` in eval mode. If the tool cannot run, report the blocker without a
substitute report.

Do not commit, push, post remote comments, or rerun the review automatically. Human review remains required before integration.
