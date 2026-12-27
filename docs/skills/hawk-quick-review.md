# hawk-quick-review

Reviews uncommitted changes made in the current chat, including earlier turns and fixes.

## When to use

- When you ask to review local changes or the worktree before a commit.
- For an existing area without a diff use [hawk-project-review](hawk-project-review.md).

## How it works

- Only the default and latest reviews filter changes by chat ownership, even within a shared file.
  They report gaps in the chat history and review only known edits.
- Other scopes include eligible changes regardless of author. No review changes the Git index.
- All hosts follow the same [delegation policy](../../skills/hawk-quick-review/SKILL.md#host-behavior-and-researcher-models).
  The main agent handles straightforward changes directly. Complex migrations, complex changes across systems
  and other serious risks that are hard to verify get independent expert review. Up to three reviewers can
  work in parallel while the main agent covers the remaining areas.
- A repeat review in the same chat reruns each earlier researcher's assignment whole when any of its files
  changed, skips one that two reviews in a row found clean and that has not changed since, and names the skipped
  ones in the report. Reviewers open skipped code only to check a specific suspected defect or compatibility claim.
- The owner's [Codex](../../environment/codex/rules.md), [Claude Code](../../environment/claude/rules.md) and
  [Antigravity](../../environment/antigravity/rules.md) settings select models, roles and reasoning.
  Every reviewer checks for simplifications. Follow-ups focus on the unresolved question.
- The report lists the reviewer count, models, reasoning and reasons for expert reviews or High effort. It checks child
  session metadata when available and labels unconfirmed values as requested or unknown.
- The main agent checks what users rely on in each area and groups failures by cause. Accepted limits of a
  best-effort tool stay out of the findings. A broken guarantee or regression still blocks the commit.
- Every run checks knowledge and agent compatibility once across the whole change, including documentation
  closure in skipped areas. The main agent verifies findings as they arrive and follows up on gaps.
- Every review starts by printing its rules with a [start number](../submit-review.md#review); a report without that
  number is rejected.
- The project stays read-only. [Report submission](../submit-review.md) validates the result and stores it
  outside the project. Pass its ID to [hawk-fix-review-findings](hawk-fix-review-findings.md) in the same project.

## Invoke

- Claude Code / Antigravity: `/hawk-quick-review`; Codex: `$hawk-quick-review`
- Whole worktree: `/hawk-quick-review all` or `/hawk-quick-review full`
- Focus: `/hawk-quick-review Make sure data consistency is not compromised`
- Staged only: `/hawk-quick-review staged`
- Staged plus a named new file: `/hawk-quick-review staged include untracked src/new.ts`
- Some paths only: `/hawk-quick-review only src/api check error handling`
- Since the previous review in this chat: `/hawk-quick-review only the latest changes`
- Explicit parallel researchers: `$hawk-quick-review using parallel sub-agents`

“Review all uncommitted changes” selects the whole worktree. “Check all error paths” sets a focus within
the current scope. A path limit such as `all only src/api` restricts both the review and its readiness statement.

![hawk-quick-review output in Codex](../assets/hawk-quick-review-codex.png)

![hawk-quick-review output in Claude Code](../assets/hawk-quick-review-claude-code.png)

The full workflow is in [SKILL.md](../../skills/hawk-quick-review/SKILL.md).
