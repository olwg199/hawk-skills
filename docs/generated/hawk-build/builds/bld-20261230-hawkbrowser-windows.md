---
id: bld-20261230-hawkbrowser-windows
title: HawkBrowser on Windows and the new name
status: in progress
started: 2026-12-30
updated: 2026-12-30
---

# HawkBrowser on Windows and the new name

## Current checkpoint

- Status owner: [Plan](#plan)
- Settled contracts: [architecture and limitations](../../../../tools/browser/README.md), [installation](../../../../tools/browser/AGENT_INSTALL.md)
- Last verification: 2026-12-30 — `npm test` in `tools/browser` and a live check in Chrome on Windows — pass

## Plan

### Outcome

The browser extension works with Chrome on Windows through the same tools as on macOS, and is called HawkBrowser everywhere.

### Needed

- N1 — Windows support for the browser extension.
- N2 — The name is HawkBrowser, written without a space, with no BeatBrowser names left.
- N3 — Adapt the existing connection test and add Windows tests.
- N4 — Install it on the owner's Windows computer and connect Claude Code, Codex and Antigravity.

### Decided

- D1 — A named pipe carries the local connection on Windows, since Node.js has no Unix sockets there and a TCP port would be open to every local process.
- D2 — The pipe gets a random name on every start, recorded in the home directory, so another account cannot take the name before the host first uses it. After a crash the name [can still be taken](../../../../tools/browser/README.md#limitations).
- D3 — Chrome starts the host through a `.cmd` file, which passes binary data unchanged and needs no compiled launcher.
- D4 — The host, directory, package and MCP entry use the technical name `hawkbrowser`; the license notice and the cloud key patterns of the security check keep their original names.

### Work items

- **W1 — Local connection** · `done` — 2026-12-30 — `npm test` passes
  - Why: N1, D1, D2
  - Work: named pipe branch next to the unchanged Unix socket branch.
  - Paths: modify `tools/browser/src/channel.js`, `tools/browser/src/bridge.js`, `tools/browser/src/rpc.js`
  - Verification: `npm test`
- **W2 — Host registration** · `done` — 2026-12-30 — `npm test` passes
  - Why: N1, D3
  - Work: launcher, manifest and registry key without overwriting other values.
  - Paths: add `tools/browser/scripts/windows-host.mjs`, `tools/browser/scripts/host-files.mjs`; modify `tools/browser/scripts/install-host.mjs`, `tools/browser/package.json`
  - Verification: `npm test`
- **W3 — Tests** · `done` — 2026-12-30 — `npm test` passes
  - Why: N3
  - Work: both systems in the connection test, a Windows test file.
  - Paths: modify `tools/browser/test/local-mcp.test.js`; add `tools/browser/test/windows-host.test.js`
  - Verification: breaking each new condition in a copy fails a test, except the simultaneous start check
- **W4 — Documentation** · `done` — 2026-12-30 — runtime commands run on Windows
  - Why: N1, N2
  - Work: Windows installation, connection and limitations.
  - Paths: modify `tools/browser/README.md`, `tools/browser/AGENT_INSTALL.md`, `tools/browser/AGENTS.md`, `README.md`
  - Verification: commands run in PowerShell
- **W5 — Installation and live check** · `done` — 2026-12-30 — the tools below work in Chrome
  - Why: N4
  - Work: runtime, host registration, client entries, check in Chrome.
  - Paths: modify `tools/browser/extension/background.js`, `tools/browser/extension/workspace.js` for problems the check found
  - Verification: `tabs`, `open`, `read`, `click` and `screenshot` in Chrome
- **W6 — Rename** · `waiting approval` — 2026-12-30
  - Why: N2, D4
  - Work: the code, tests and docs are renamed; the rule files wait for approval of their wording.
  - Paths: modify `tools/browser/`, `environment/rules.md`, `environment/tools/browser.md`
  - Verification: search for the old names

### Boundaries

- Out of scope: other browsers, Linux.
- Preserved: tools, site access rules and the Unix socket checks on macOS.

### Acceptance checks

- [x] The popup shows **Connected** on Windows, and an agent opens and reads a page.
- [x] A screenshot arrives without bringing the agent window forward.
- [x] `npm test` passes on Windows.

## Research

### Current behavior and evidence

- Named pipe permissions — the owner, administrators and the system have full access; other accounts can only read.
- `reg query` with `/ve` and `/f` — reports a match for any default value, so the check omits `/ve`.
- `reg add` without `/f` — waits for an answer when the key exists.

### Candidate approaches

- Compiled launcher — avoids `cmd.exe` but adds a build step and an unsigned binary.

## Project memory

- Path: `docs/generated/hawk-build/project.md`
- Status: unchanged — 2026-12-30

## Plan deviations

- The owner added N2 when approving the plan. Existing macOS installations must be registered again under the new name.

## Delegated work

_None._

## Implementation iterations

- W1, W2, W3 — Windows branch, registration and tests — `npm test` passes.
- W6 — Names in code, tests and docs — `npm test` passes.
- W5 — First check in Chrome on Windows: `tabs`, `open`, `read`, `find`, `click`, `wait` and `close_tab` work. The extension stayed off after the first load, so it now starts on installation too. Chrome chose a window too small for screenshots, so the agent window now has a fixed size. After a reload the extension connected by itself and returned a full screenshot from a covered window. The start right after the first installation was not checked in Chrome.

## Findings

_Not finalized._
