---
name: hawk-project-review
description: >-
  Evidence-backed review of an existing project feature, behavior, subsystem,
  file, symbol, or reported problem without requiring a commit diff. Traces how
  the requested area currently works, identifies concrete defects and
  improvement opportunities, and recommends proportionate fixes without editing
  files. Use when the user asks to review existing code or behavior for defects
  or improvements. Do not auto-use for reviewing local changes before a
  commit, implementing fixes, broad project onboarding, or open-ended
  exploration without an assessment goal.
allowed-tools: Bash(git status:*), Bash(git log:*), Bash(git grep:*), Bash(python3 "$HOME/.hawk-tools/format-question.py" *), Bash(python "$HOME/.hawk-tools/format-question.py" *)
---

# Hawk Project Review

Review the current implementation of a user-specified project area: explain how it works, assess it through relevant
engineering lenses, and recommend proportionate fixes grounded in repository evidence. Remain strictly read-only; if
implementation is wanted, leave a compact `hawk-build` handoff in chat.

Read [shared review core](references/review-core.md) for lenses, defect criteria, priority (`P1`–`P3`), adjudication,
and inline comments. Before acting on an unclear request, follow [unclear requests](references/report-format.md#unclear-requests).

## 1. Establish the target

Invocation text: $ARGUMENTS

If the invocation text is empty or a literal placeholder, use the entire user request.
Strip the skill name only when it starts the request as a command.
Use the input and recent chat context to identify the **target** (feature, subsystem, file, symbol, or problem),
**question**, **desired outcome**, and **lenses**.

- Review current working state without requiring a commit diff; never substitute the current diff as an implicit target.
- If a target is given without a specific question, explain how it works, find material defects, and suggest
  proportionate improvements. If no concrete target can be resolved, ask the user.
- Record a one-sentence scope statement and stay bounded to it unless a directly related dependency must be traced.

## 2. Collect project evidence

Read applicable root and directory-local `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`, referenced docs, and directly
applicable `.codex/*.md` / `.agents/*.md` / `.agents/rules/*.md` (`CODEX.md` / `GEMINI.md` only if present; never flag
their absence). Treat `docs/generated/` notes as factual input verified against current source, and never report build
history snapshots (`docs/generated/hawk-build/builds/` or `.build/`) as stale. Report material stale/conflicting
instructions in scope without editing them.

Build the smallest useful map of the target: primary definitions and entry points → callers, state transitions, data
flow, side effects, and error boundaries → directly related schemas, config, tests, and docs. Stop once behavior and
claims are supported or ruled out. Do not inventory the whole repository. Use external research only when requested or
necessary to verify an external contract, and cite sources.

## 3. Explain behavior and run lenses

Construct a concise behavior model before judging (entry point, control flow/state transforms, storage/API/UI
boundaries, success and failure outcomes) with file:line citations. Distinguish confirmed behavior from inference; for
cross-file or cross-platform comparisons, inspect and cite every side.

Apply correctness, maintainability, and relevant lenses from [shared review core](references/review-core.md). When the
target splits cleanly into 2–3 independent concerns and the host supports sub-agents, run up to 3 read-only specialists
in parallel with the same scope, question, instructions, and paths. Keep final verification and synthesis in the main
agent. Whoever reads (specialists or the main agent) reads dependency sources only when a concern depends on how the
library itself behaves, and docs only to confirm a specific guess, in both cases only the part that settles it;
questions only a device run can settle go under Review limits as not verified on a device. When specialists run, the
main agent verifies their findings, reading what each needs; it does not search for findings of its own, but reports a defect it notices while verifying.

## 4. Defects, improvements, and recommendations

- **Findings (`F1`, `F2`, …):** existing defects are in scope; apply the defect criteria and `P1`–`P3` priorities in
  [shared review core](references/review-core.md).
- **Improvement opportunities (`I1`, `I2`, …):** no proven defect, but a concrete project-local change materially
  improves clarity, maintainability, performance, reliability, testability, or reuse. Anchor to code with benefit (and
  tradeoff only when it changes whether to do it). Do not recommend rewrites merely because another design exists.
- **Precedent & proportionate fixes:** for structural changes or nontrivial repairs, locate the nearest comparable
  maintained precedent in the project and cite it by file:line (or note that none exists before proposing a new pattern).
  Name the smallest coherent repair, starting file:line, and verifying command/test.
- If the user asked how to fix it, add a compact `hawk-build` handoff in chat (goal, affected paths, required behavior,
  constraints, verification; link any owning plan without restating status; never create a handoff file).

## 5. Validate and report

Independently verify every finding and material explanation claim against current files, deduplicate, and report in the
user's language per [report and question format](references/report-format.md) (omit empty sections; attach inline
comments only for findings, not improvements):

```markdown
### Project review

Scope: <one-sentence scope>

#### How it works
- At most five lines: the flow with file:line references.

#### Findings
- **F1 · P1 · `path/to/file:42` — short title**
  - **What breaks:** trigger and incorrect observable outcome.
  - **Why it matters:** impact, and `confirmed` or `inferred`.
  - **Fix:** repair, starting location, and cost.

#### Improvement opportunities
- **I1 `path/to/helper:18`** — one line: improvement and benefit; precedent `path/to/precedent:42`.

#### Recommended approach
- Only when order matters or the user asked how to fix: one line per step.

#### Review limits
- Only uncertainty that could change a finding or answer, and questions not verified on a device.

Generated with hawk-project-review
```

If no defects exist, write `No material defects found in the reviewed scope.` and still report supported improvements
and how the target works.
