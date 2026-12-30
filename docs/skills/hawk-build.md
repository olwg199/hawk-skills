# hawk-build

Plans and carries out a feature, fix, refactor or technical investigation, and keeps a record of it.

## When to use

- Starts by itself for larger work: a new feature, a change across several parts of the project, stored data, an API,
  security or architecture, a problem whose cause is unknown, and continuing or finishing a build.
- Does not start by itself for a small clear edit, such as a one-place fix or a tweak to finished work. Call it by name
  when that edit should be logged in the build history.
- Not for explanations, read-only reviews or documentation-only requests (that is [hawk-docs](hawk-docs.md)).

## How it works

- **Lightweight path:** a clear, localized change is made, verified and logged as one entry in the build history.
- **Full lifecycle:** research, a plan in the shared plan shape for your approval, implementation, verification and a
  build record. Work items can be approved, revised or excluded by ID.
- Tests are run but never changed unless you asked for that test change.
- Resume unfinished work with "Continue the next item of <record or plan path> that is not done."
- Both build paths can delegate focused research and isolated changes while the coordinator continues independent work.
- The final report goes through [report submission](../submit-review.md#report), which rejects a missing or wrong field.
- Finished work closes the project docs it settled. Commits only with your approval, never automatic.

## What it writes

- `docs/generated/hawk-build/builds/`: build records and the history index.
- `docs/generated/hawk-build/project.md`: a short reusable project map.

## Invoke

- Claude Code / Antigravity: `/hawk-build Add account rate limiting`
- Codex: `$hawk-build Research, plan, and build account rate limiting`

The full workflow is in [SKILL.md](../../skills/hawk-build/SKILL.md).
