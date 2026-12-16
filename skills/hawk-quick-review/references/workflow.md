# Quick Review phases and routing

Read when running Phases 1–3 of `hawk-quick-review`. Lenses, defect criteria, priority (`P1`–`P3`), and inline comment
rules live in [shared review core](review-core.md); candidate reporting and the final finding gate live in
[adjudication](adjudication.md).

## Phase 1 — Inventory and routing

After resolving scope, send independent assignments early. Review the remaining areas and connecting contracts
while researchers work. Verify candidates as they arrive. Wait only when no independent work remains.
Reconcile coverage before deciding readiness. Never repeat discovery just to stay busy.

1. **Change inventory:**
   - Resolve [scope](../SKILL.md#invocation-focus) before reading diffs. For chat and latest, start with actual
     edits visible in this conversation, including delegated work and identified user edits. Include both paths
     of renames and any deletions. Reading or mentioning a file, its timestamp or its staging state proves nothing
     about authorship. Use no transcript scanner, tracking files or temporary index.
   - Start with `git status --short --untracked-files=all -- <paths>`. Keep explicit path limits in every
     scope. Never run a path-limited command with an empty path list.
   - For `staged`, inspect only `git diff --cached -- <paths>` plus explicitly included untracked files.
     In other scopes, for tracked paths with changes in both status columns or without a `HEAD`, inspect
     `git diff --cached -- <paths>` and `git diff -- <paths>` separately, even if the combined diff is empty.
     Apply the selected scope to each version and identify which version contains any defect.
     For other tracked paths, use `git diff HEAD --name-status` and `git diff HEAD --stat` with the same limits.
   - For chat and latest scopes only, compare each hunk with edits visible in the conversation. Include only
     attributable lines, even within a shared hunk. Exclude unrelated, committed or reverted edits. If history
     is incomplete or changes overlap inseparably, review the known portion and identify the gap. Never silently
     include the entire file.
   - A known empty selection goes directly to the empty-scope compatibility pass.
   - Review eligible source, config, test, migration and doc changes, including relevant `docs/generated/`
     Markdown and untracked files within the resolved scope. Skip
     scratch, binary, cache, log, vendored, and secret-looking files and list skipped/excluded paths in the output.
   - Give each researcher the selected paths and any hunk or line limits, including the compatibility researcher.
     Read surrounding code only for context. Findings must concern the selected changes or governing contracts.
2. **Intent snapshot:** for each area, state what users rely on, what is best-effort, and which limits the user
   accepted. Include the cost of failure and the scale of the project. Separate stated requirements from inference.
   If a missing decision changes what counts as a defect, ask as the report format directs. Keep earlier reports
   out of the assignments.
3. **Repo instructions:** list for the assignments the paths of applicable root and directory-local `AGENTS.md`,
   `AGENTS.override.md`, `CLAUDE.md`, optional `CODEX.md` / `GEMINI.md` if present, directly applicable `.codex/*.md` /
   `.agents/*.md` / `.agents/rules/*.md`. Each owner reads applicable instructions and identifies affected
   docs/knowledge (excluding build history). Follow the [compatibility path](../SKILL.md#knowledge-and-agent-compatibility-pass)
   before loading further setup guidance.
4. **Group & route:** group changes by affected behavior and contracts. Apply
   [who reviews](../SKILL.md#host-behavior-and-researcher-models) to each group. Use up to three independent
   reviewers, including experts. Keep related changes together. One owner can cover several lenses. Cover
   every eligible path and connecting contract without sampling. Check that moves and renames preserve
   imports, discovery, registration and packaging.

## Phase 2 — Research assignment

Review your own areas with the selected lenses plus simplification. When working alone, proceed to Phase 3.
For delegated work, tell the researcher to read the [researcher brief](researcher-brief.md) by its
absolute path; the brief holds the fixed rules, so never copy them into the assignment. Then give only the variable
part, without copying the full chat or diff:

```text
Read <absolute path of references/researcher-brief.md> first.
Area: <bounded area>. Lenses: <lenses>.
Question: <which intended outcome fails, for whom, and under what supported conditions?>
Intent and focus notes: <what users rely on, what is best-effort, accepted limits>.
Scope and diff command: <command>. Assigned paths: <paths and untracked files>.
Instructions: <applicable instruction paths>. Contracts: <connecting contracts>.
Verification: <commands the user asked to run, or "none">.
Compatibility: <only if assigned: "run the pass" with the whole eligible file list and the absolute path of SKILL.md>.
```

Name a file for the researcher to read when the user asked for it or a specific claim needs it, and say which claim.
A question that only a run on a device or simulator can settle is not assigned for code reading.

## Phase 3 — Main-agent adjudication

- Before reporting, reconcile the reviewer count with successful launches by agent ID. Count each new
  agent once, even if it did not finish. Exclude failed launches and follow-ups with the same agent.
  If IDs are unavailable, use the host's confirmed launches.
- When supported, check each reviewer's child session metadata before reporting, even if the launch
  response omitted the settings. Match only this review's launches by ID. In Codex App, if needed, use
  the current review's parent turn (`read_thread`, `includeOutputs: false`) to map `subAgentActivity.agentPath`
  to `agentThreadId`. Call `read_thread` with that child ID and `includeTurns: false` for metadata only.
  Use `thread.model` and `thread.reasoningEffort` independently, or the host's equivalents.
  Prefer confirmed child settings over requested settings and note any mismatch. Never infer actual
  values from a role or parent default. Missing metadata does not change the count or trigger a rerun.
- Verify coverage against the inventory. Resolve gaps using the same [delegation policy](../SKILL.md#host-behavior-and-researcher-models).
  For follow-ups pass only the unresolved question, relevant evidence and necessary context. Do not repeat
  the area's review. Coverage summaries never appear in the final review.
- For each candidate, read whatever settles it: current source, diff, callers, contracts, docs and counterevidence.
  First establish what the area promises. Then check the trigger, consequence, evidence, independent
  failures and cost of a proportionate remedy against the final finding gate.
- Compare repeated reports by cause and observable outcome during adjudication only. Keep researchers fresh.
  Deduplicate code and compatibility candidates, and apply the
  [final finding gate](adjudication.md#final-finding-gate-and-proportional-remedies) plus
  [simplification / test rules](adjudication.md#simpler-approaches). Never mention rejected candidates or scores.
- Limit readiness and the suggested message to the reviewed scope. Never imply the entire index is ready from a
  chat-only review. Withhold readiness if attribution gaps leave requested edits unreviewed.
- Assign stable IDs (`F1`, `S1`, `T1`, …). Withhold readiness on any finding, `blocked`/`not verified` compatibility,
  skipped important untracked files, unresolved consequential questions, or required unrun repo checks. Simplification
  leads and test ideas never block readiness.
- List questions only a device or simulator run can settle on the `Not verified on a device:` line; they do not
  block readiness.
- Include one `Suggested commit message:` line for non-empty reviews: one plain-language sentence, uppercase start,
  ending period, no conventional-commit prefix, quotes, or code formatting.
