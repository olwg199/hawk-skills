# hawk-fix-review-findings

Fixes the findings (`F1`) and simplification leads (`S1`) of a review you supply.

## When to use

- When you ask to fix or address supplied review output. Comments can skip or prioritize items by ID
  ("Skip F2; prioritize F1 and S1").
- Not for new reviews, general bug fixes or test suggestions.

## How it works

- Starts from each reported file and line and reads only the code it needs; never reruns the review.
- Independent findings can go to up to three parallel subagents.
- Fixes only findings the code or text proves; skips unproven corner cases and names the missing proof.
- Names the cause and repairs the same proven cause in files that repeat it, found by one search.
- Stops to compare approaches when a fix grows, needs a special case, conflicts with another fix or reworks an
  earlier one; never reverts other people's changes.
- Rereads its own changes for new breakage before running checks.
- Runs the smallest relevant checks once for the batch; updates existing tests when a finding changes their contract, and proposes concrete fixes for remaining failing tests (such as implementation-coupled tests) to apply on your approval.
- Closes the project docs the fixes settled and reports them in a `Docs:` line. Never commits or pushes.

## Invoke

- Claude Code / Antigravity: `/hawk-fix-review-findings`
- Codex: `$hawk-fix-review-findings Fix the findings from the preceding review`

The full workflow is in [SKILL.md](../../skills/hawk-fix-review-findings/SKILL.md).
