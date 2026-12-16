# Quick Review phases and routing

Read when running Phases 1–3 of `hawk-quick-review`. Lenses, defect criteria, priority (`P1`–`P3`), and inline comment
rules live in [shared review core](review-core.md); candidate reporting and the final finding gate live in
[adjudication](adjudication.md).

## Phase 1 — Inventory and routing

In delegated mode the main agent inventories, resolves scope and writes the brief. Read hunks only as needed
to attribute edits or route work. Leave defect discovery to the researchers. As results arrive, verify
independent candidates and reconcile coverage while other assignments run. Wait for outstanding evidence
before deciding readiness. Never repeat repository discovery just to stay busy.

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
   out of the brief.
3. **Repo instructions:** list for the brief the paths of applicable root and directory-local `AGENTS.md`,
   `AGENTS.override.md`, `CLAUDE.md`, optional `CODEX.md` / `GEMINI.md` if present, directly applicable `.codex/*.md` /
   `.agents/*.md` / `.agents/rules/*.md`; the researcher reads them and finds the affected docs/knowledge (excluding
   [build history](agent-instruction-layout.md#build-history)). In single-agent mode, the main agent does both itself.
4. **Group & route:** first decide [who reviews](../SKILL.md#host-behavior-and-researcher-models) from the measured
   size and risky areas; a diff the main agent reviews alone skips the rest of this step. Group eligible changes by
   affected behavior and contracts (check every eligible change; never sample). Keep related changes with one
   researcher, who confirms moves/renames preserve imports, discovery, registration and packaging. One researcher can
   cover several lenses. Split across up to three parallel reviewers only for substantial independent context or
   risk. Give each risky area in who reviews its dedicated researcher. Give every eligible path and connecting
   contract an owner.
   Apply the [model and reasoning policy](../SKILL.md#host-behavior-and-researcher-models) to each assignment.

## Phase 2 — Research assignment

In single-agent mode, run one coherent review with the selected lenses + simplification, then Phase 3. In delegated
mode, pass intent, focus notes, instruction paths, owned paths, and contracts without copying full chat/diff. The
question covers what the diff can break. Name a file for the researcher to read when the user asked for it or a
specific claim needs it, and say which claim. A question that only a run on a device or simulator can settle is not
assigned for code reading. The brief:

```text
Read-only investigation of <bounded area> using <lenses> plus simplification. Do not edit files; run builds/tests only if the user explicitly requested verification.
Question: <which intended outcome fails, for whom, and under what supported conditions?>.
Inputs: intent, focus notes, scope and diff command, assigned paths/untracked files, applicable instructions, clear-code rules (references/code-clarity.md), review core (references/review-core.md — read only Review lenses), candidate rules (absolute path of references/adjudication.md — read only Candidate reporting, Simpler approaches, High-value test suggestions), connecting contracts.
What to read: your assigned diff, the project's own files it directly touches or depends on (definitions, callers, nearby tests), and the files the assignment names. Read beyond that only to settle a specific claim about the diff, naming the claim first. Read dependency sources (node_modules, vendored code, framework internals) only when a candidate depends on how the library itself behaves, and then only the function that settles it. Read docs only to confirm a specific guess, and only the section about it. Stop when every changed hunk is read and each concern is settled, ruled out or has its missing check named; a concern you cannot settle this way goes back as an unknown.
Compatibility (in one researcher's brief only, with the whole eligible file list): after reading the diff, run the fast path or the full pass of the knowledge and agent compatibility check as defined in its section of the skill (absolute path of SKILL.md); when unsure, run the full pass. For the full pass, run the scoped checks of its reference (absolute path of references/knowledge-compatibility.md) and read what they require; the What to read bound does not limit this check. Return its candidates in the same packet shape.
Return a compact coverage summary (paths/behavior inspected, contracts checked, gaps) and candidate packets: category, current path/lines, claim, concrete signal, trigger and suspected outcome or simpler alternative, supporting evidence, counterevidence, unknowns, exact missing verification, claim confidence, and impact/value separately. Do not apply the final finding threshold or discard a concrete concern merely because one evidence link remains unverified. Return relevant test ideas separately, and name any check the repo instructions require before commit. The main agent decides what reaches the final review.
```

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
- Verify researcher coverage against the inventory and route gaps to bounded follow-ups. If a Low task
  proves more complex, escalate the open question to Medium. Escalate a consequential question still
  unresolved at Medium to High. Pass only that question, relevant evidence and necessary context to a fresh
  researcher. Do not repeat the area's review. Coverage summaries never appear in the final review.
- For each candidate, read whatever settles it: current source, diff, callers, contracts, docs and counterevidence. Do
  not search for new findings yourself; a defect you notice while verifying goes through the same gate as researcher
  candidates. First establish what the area promises. Then check the trigger, consequence, evidence, independent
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
