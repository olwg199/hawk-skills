# hawk-environment-setup

Applies the owner's global Claude, Codex and Antigravity rules, hooks and Git settings from `environment/`.
If you use these skills yourself, ignore `environment/` or replace its rules with your own.

## When to use

- When you ask to set up, sync, check or repair your environment or global rules.
- Not for the skill set ([hawk-skills-update](hawk-skills-update.md)) or project rules
  ([hawk-project-rules-review](hawk-project-rules-review.md)).

## How it works

- The command hooks are best-effort safeguards against accidental attribution and secret output. They check
  common patterns. An allowed command can still print secrets. Keep sensitive values out of the session.
- In Claude Code a line-ending hook puts back the endings `.gitattributes` asks for in each file the agent's edit
  tools write, and tells the agent when it fixed one.
- Pulls on `main` (otherwise uses the files as they are), checks the home folder, applies and reports. Home files are
  copies, so a branch switch never breaks a running session.
- A home file edited at home is replaced only after you agree, and the old one is backed up first.
- [Claude Code](../../environment/claude/agents/) and [Codex](../../environment/codex/agents/) each receive
  their own subagent roles. Your main model stays local.
- After a Codex update, run setup to refresh the existing Auto-review policy from `codex debug models --bundled`
  with the [publishing rules](../../environment/codex/auto-review.md). This step needs Python 3.11+ and the Codex CLI.
  Missing policies stay unset. Custom policies and manual edits are preserved.
- Rules for one computer live outside git; the skill proposes them and offers to drop what the shared rules already
  cover.
- Instructions for one tool are separate files, shared or for one computer, copied into every agent's own folder; the
  global rules only list when to read each one, which keeps the always-loaded rules short.
- `check` reports local user and path markers. Follow the [manual privacy check](../../skills/hawk-environment-setup/SKILL.md#rules)
  before committing. The check does not prevent a push.
- Shared rules are edited in `environment/`; some sections come from `docs/`
  ([which ones](../working-with-agents.md#maintaining-these-skills)).

## Invoke

- Claude Code / Antigravity: `/hawk-environment-setup` (or `/hawk-environment-setup check`)
- Codex: `$hawk-environment-setup`

What it copies, merges and sets, and where backups and local rules go, is in
[SKILL.md](../../skills/hawk-environment-setup/SKILL.md).
