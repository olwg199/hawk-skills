# hawk-fix-review-findings

By default, fixes reported findings (`F1`) and applies suggested simplifications (`S1`). Test suggestions (`T1`) stay advisory.

## When to use

- When you ask to fix or address supplied review output. Comments can skip or prioritize items by ID
  ("Skip F2; prioritize F1 and S1").
- Not for new reviews, general bug fixes or test suggestions.

## How it works

- Uses the supplied review ID from the same project or an older text report. If the record expires,
  [resupply the complete report](../submit-review.md#fix). Submission checks the F and S IDs and returns
  a separate ID for the fix report.
- Starts from each reported file and line and reads only the code it needs; never reruns the review.
- Even a single low-risk fix or simplification can go to a helper. The coordinator continues independent
  repairs and verifies the combined result once.
- Checks findings against the original goal. Skips accepted limitations and chooses repairs that fit the
  risk and the project's complexity.
- Groups related findings into one repair and preserves each finding ID in the report.
- Stops to compare approaches when a fix grows, needs a special case, conflicts with another fix or reworks an
  earlier one; never reverts other people's changes.
- Rereads its own changes for new breakage before running checks.
- Runs the smallest relevant checks once for the batch; updates existing tests when a finding changes their contract, and proposes concrete fixes for remaining failing tests (such as implementation-coupled tests) to apply on your approval.
- Closes the project docs the fixes settled and reports them in a `Docs:` line. Never commits or pushes.

## Invoke

- Claude Code / Antigravity: `/hawk-fix-review-findings`
- Codex: `$hawk-fix-review-findings Fix the findings from the preceding review`

The full workflow is in [SKILL.md](../../skills/hawk-fix-review-findings/SKILL.md).
