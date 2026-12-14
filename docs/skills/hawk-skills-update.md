# hawk-skills-update

Checks for published skill updates and installs them on request for Claude Code, Codex and Antigravity.

## When to use

- Ask whether updates are available, or ask to install them. For personal settings use [hawk-environment-setup](hawk-environment-setup.md).

## How it works

- **Check only** — on `main`, fetches and names changed skills or reports that only other files changed.
  It leaves the checkout and installed links untouched.
- **Default update:** only on `main`; fetches, pulls new commits and refreshes the links, so added, renamed and deleted skills
  stay in sync. It never switches branches.
- **`--local`:** refreshes the links from the current checkout without fetching, pulling or switching branches; use it
  to try local edits or a branch.
- The installer switches an SSH clone of the official repository to HTTPS fetches and keeps SSH for pushes; any
  other `origin` is changed only after your yes.
- Restart or reload the agent session after installation.

## Invoke

- Claude Code / Antigravity: `/hawk-skills-update` or `/hawk-skills-update --local`
- Codex: `$hawk-skills-update` or `$hawk-skills-update --local`

The full workflow is in [SKILL.md](../../skills/hawk-skills-update/SKILL.md).
