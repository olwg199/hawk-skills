# hawk-skills-update

Checks for published skill updates and installs them on request for Claude Code, Codex and Antigravity.

## When to use

- Ask whether updates are available, or ask to install them. For personal settings use [hawk-environment-setup](hawk-environment-setup.md).

## How it works

- **Check only** — on `main`, fetches and names changed skills or reports that only other files changed.
  It leaves the checkout and installed copies untouched.
- **Default update** — on `main`, pulls new commits and updates installed copies, including added, renamed and removed skills.
- **`--local`** — copies the current checkout without fetching, pulling or switching branches. Use it after editing a skill.
- The installer switches an SSH clone of the official repository to HTTPS fetches and keeps SSH for pushes; any
  other `origin` is changed only after your yes.
- Restart or reload the agent session after installation.

## Safe updates

The installer checks each copy against its file list and checksums before replacing or deleting it.
For an older copy listed by the installer without checksums, it compares the folder with the checkout
and, when available, the local Git versions at `HEAD` and `HEAD^`.

If a folder cannot be verified, the installer keeps it. A conflict with an incoming skill stops the update.
Save any personal files and resolve the name conflict before retrying. After an interrupted copy, rerun the installer.

## Invoke

- Claude Code / Antigravity: `/hawk-skills-update` or `/hawk-skills-update --local`
- Codex: `$hawk-skills-update` or `$hawk-skills-update --local`

The full workflow is in [SKILL.md](../../skills/hawk-skills-update/SKILL.md).
