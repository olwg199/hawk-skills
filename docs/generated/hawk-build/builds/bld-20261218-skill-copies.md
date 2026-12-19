---
id: bld-20261218-skill-copies
title: Safe skill updates
status: complete
started: 2026-12-18
updated: 2026-12-18
---

## Findings

- **Outcome** — The installer validated skill names, checked ownership before cleanup and replacement, and allowed retries after interrupted copies. Installation guidance now describes local copies.
- **Lessons** — A list of names could authorize removal of unrelated directories. Writing it only after the final copy also left earlier copies unrecognizable after a failure. Each completed copy now carries its own inventory.
- **Contracts to keep** — [Safe updates](../../../skills/hawk-skills-update.md#safe-updates).
- **Last verification** — 2026-12-18 — Installer and skill tests passed. Local Git migration checks and regression checks passed on macOS. Windows was not exercised.
