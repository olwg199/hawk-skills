# Quick Review phases and routing

Read when running Phases 1–3 of `hawk-quick-review`. Lenses, defect criteria, priority (`P1`–`P3`), and inline comment
rules live in [shared review core](review-core.md); candidate reporting and the final finding gate live in
[adjudication](adjudication.md).

## Phase 1 — Inventory and routing

The main agent coordinates without researching every hunk:

1. **Change inventory:**
   - Default: `git diff HEAD --name-status` and `git diff HEAD --stat` (`git diff --cached` for `staged`, `-- <paths>`
     for path scope; combine `--cached` and unstaged if `HEAD` is unavailable).
   - Untracked: `git status --short --untracked-files=all` (`staged` excludes untracked unless requested). Review
     commit-eligible source/config/test/migration/doc files (including relevant `docs/generated/` Markdown); skip
     scratch, binary, cache, log, vendored, and secret-looking files and list skipped/excluded paths in the output.
   - Read selected hunks only to assign ownership or clarify intent; fetch the full diff only in single-agent mode.
2. **Intent snapshot:** summarize the user's stated goal (never earlier review rounds/fixes). If unclear and materially
   affects bug vs expected behavior, ask with 2–3 concise options when interactive; otherwise proceed and separate
   stated intent from inference. Never use intent to suppress bugs, regressions, security issues, or broken contracts.
3. **Repo instructions:** collect applicable root and directory-local `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`,
   optional `CODEX.md` / `GEMINI.md` if present, directly applicable `.codex/*.md` / `.agents/*.md` / `.agents/rules/*.md`,
   and affected docs/knowledge (excluding [build history](agent-instruction-layout.md#build-history)).
4. **Group & route:** group eligible changes by affected behavior and contracts (check every eligible change; never
   sample). Keep related changes with one researcher (confirm moves/renames preserve imports, discovery, registration,
   packaging). Add a separate researcher (normally <= 3 total) only for substantial separate context or independent
   consequential risk (e.g., DB migration, auth, concurrency). Give every eligible path and connecting contract an owner.

## Phase 2 — Research assignment

In single-agent mode, run one coherent review with the selected lenses + simplification, then Phase 3. In delegated
mode, pass intent, focus notes, applicable instructions, owned paths, and contracts without copying full chat/diff:

```text
Read-only investigation of <bounded area> using <lenses> plus simplification. Do not edit files; run builds/tests only if the user explicitly requested verification.
Question: <owned behavior, risk, or unresolved interaction>.
Inputs: intent, focus notes, scope and diff command, assigned paths/untracked files, applicable instructions, clear-code rules (references/code-clarity.md), review core (references/review-core.md — read only Review lenses), candidate rules (absolute path of references/adjudication.md — read only Candidate reporting, Simpler approaches, High-value test suggestions), connecting contracts.
Read your assigned diff and needed source context (definitions, callers, schemas, nearby tests). Avoid broad repo sweeps or unrelated architecture review.
Return a compact coverage summary (paths/behavior inspected, contracts checked, gaps) and candidate packets: category, current path/lines, claim, concrete signal, trigger and suspected outcome or simpler alternative, supporting evidence, counterevidence, unknowns, exact missing verification, claim confidence, and impact/value separately. Do not apply the final finding threshold or discard a concrete concern merely because one evidence link remains unverified. Return relevant test ideas separately. The main agent decides what reaches the final review.
```

## Phase 3 — Main-agent adjudication

- Verify researcher coverage against the inventory; route uncovered paths or cross-area contract questions to bounded
  follow-ups. Coverage summaries never appear in the final review.
- For each candidate, read current source, diff, callers/contracts, and counterevidence far enough to settle the claim.
  Answer: exact initiating event? Normal supported usage? Concrete evidence? Requires another independent failure?
  Proportional remedy? Would a maintainer block the commit?
- Merge code candidates with the compatibility pass, deduplicate, and apply the
  [final finding gate](adjudication.md#final-finding-gate-and-proportional-remedies) plus
  [simplification / test rules](adjudication.md#simpler-approaches). Never mention rejected candidates or scores.
- Assign stable IDs (`F1`, `S1`, `T1`, …). Withhold readiness on any finding, `blocked`/`not verified` compatibility,
  skipped important untracked files, unresolved consequential questions, or required unrun repo checks. Simplification
  leads and test ideas never block readiness.
- Include one `Suggested commit message:` line for non-empty reviews: one plain-language sentence, uppercase start,
  ending period, no conventional-commit prefix, quotes, or code formatting.
