# hawk-quick-review

Reviews uncommitted changes made in the current chat, including earlier turns and fixes.

## When to use

- When you ask to review local changes or the worktree before a commit.
- For an existing area without a diff use [hawk-project-review](hawk-project-review.md).

## How it works

- Only the default and latest reviews filter changes by chat ownership, even within a shared file.
  They report gaps in the chat history and review only known edits.
- Other scopes include eligible changes regardless of author. No review changes the Git index.
- Up to three independent reviewers work in parallel and check for simplifications. Reasoning defaults to Medium.
  Low suits simple local checks. Dedicated security reviews and complex, high-risk questions use High.
  Follow-ups focus on the unresolved question.
- The report lists the reviewer count, models, reasoning and why each High was needed. It checks child
  session metadata when available and labels unconfirmed values as requested or unknown.
- The main agent checks what users rely on in each area and groups failures by cause. Accepted limits of a
  best-effort tool stay out of the findings. A broken guarantee or regression still blocks the commit.
- Every run checks knowledge and agent compatibility, including documentation closure. When delegated,
  one reviewer gathers that evidence. The coordinator verifies findings as they arrive and follows up on gaps.
- Read-only: fixes go to [hawk-fix-review-findings](hawk-fix-review-findings.md).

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
