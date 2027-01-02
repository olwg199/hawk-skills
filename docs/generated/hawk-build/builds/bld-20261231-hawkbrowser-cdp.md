---
id: bld-20261231-hawkbrowser-cdp
title: HawkBrowser CDP input, Shadow DOM and stability
status: in progress
started: 2026-12-31
updated: 2027-01-02
---

# HawkBrowser CDP input, Shadow DOM and stability

## Current checkpoint

- Status owner: [Plan](#plan)
- Settled contracts: [architecture and limitations](../../../../tools/browser/README.md), [installation](../../../../tools/browser/AGENT_INSTALL.md)
- Automated checks on 2026-12-31: browser tests, syntax and security checks, and repository unit tests passed. See [acceptance checks](#acceptance-checks) for live results.

## Plan

### Outcome

HawkBrowser uses per-tab Chrome debugger sessions for trusted input, file pickers and screenshots. Page actions support open Shadow DOM and same-origin frames on macOS and Windows.

### Needed

- N1 — Move page input and interactions to CDP `Input.*` for stability and minimal bot-detection footprint (no `Runtime.enable`, `Debugger.enable`, `Network.enable`, `Console.enable`; curved mouse moves, randomized point and delays).
- N2 — Cross-platform support on macOS and Windows (CSS coordinates, OS-aware `Cmd+A` / `Ctrl+A` via `chrome.runtime.getPlatformInfo()`).
- N3 — Session `chrome.debugger` attachment per tab with 10-second idle auto-detach so Chrome's debugging banner does not flicker during action sequences and clears when idle.
- N4 — Fix remaining instability sources: extended keys (`Tab`, `Backspace`, arrow keys), open Shadow DOM and same-origin `iframe` traversal, fewer false `Target changed` and `Page is loading` failures, and `download` matching across CDN redirects.
- N5 — Preserve HawkBrowser security boundaries (domain blocklist, password and masked-field protection, form/link origin checks, tab isolation, no new `manifest.json` permissions).

### Decided

- D1 — Session `chrome.debugger` attachment with 10-second idle auto-detach and immediate detach on tab release, close, block, stop or disconnect — avoids banner flicker during work and frees DevTools when idle.
- D2 — Full stability package in one build (`N1`–`N5`).
- D3 — Zero V8 debug domains (`Runtime.enable`, `Debugger.enable`, `Network.enable`, `Console.enable`) and remove `Runtime.evaluate` from `upload` (use CDP click for picker buttons and `DOM.getDocument` + `DOM.setFileInputFiles` for direct file inputs); keep `content.js` strictly in `ISOLATED` world.

### Work items

- **W1 — Session debugger manager and CDP input** · `done` — 2026-12-31 — `npm test` passes
  - Why: N1, N2, N3, D1, D3
  - Work: reuse the tab debugger for clicks, typing, keys, uploads and screenshots. Scroll native containers directly and reserve CDP wheel events for custom controls.
  - Paths: modify `tools/browser/extension/workspace.js`, `tools/browser/src/mcp-server.js`
  - Verification: `npm test` in `tools/browser`
- **W2 — Shadow DOM, same-origin iframes, relaxed failure gates and CDN downloads** · `done` — 2026-12-31 — `npm test` and `check-security.mjs` pass
  - Why: N4, N5, D2
  - Work: open Shadow DOM and same-origin `iframe` traversal with top-viewport coordinate translation in `content.js`; target prep/verify without brittle sibling-index `Target changed` on SPAs; allow DOM-ready pages during background `status === 'loading'`; accept CDN/subdomain download redirects without accepting unrelated sites.
  - Paths: modify `tools/browser/extension/content.js`, `tools/browser/extension/workspace.js`
  - Verification: `npm test` and `node scripts/check-security.mjs` in `tools/browser`
- **W3 — Tests, docs and local runtime verification** · `in progress` — see [acceptance checks](#acceptance-checks).
  - Why: N2, N4, N5
  - Work: updated browser tests and README, installed the macOS runtime and checked the reloaded extension in Chrome.
  - Paths: modify `tools/browser/test/local-content.test.js`, `tools/browser/test/local-workspace.test.js`, `tools/browser/test/local-mcp.test.js`, `tools/browser/README.md`, `docs/generated/hawk-build/builds/index.md`
  - Verification: `npm test`, `node scripts/check-syntax.mjs`, `node scripts/check-security.mjs` in `tools/browser`; `python3 -m unittest discover -s tests`; live Chrome check after reload

### Boundaries

- Out of scope: cross-origin `iframe` interaction, CAPTCHA/anti-bot bypass, new `manifest.json` permissions (`contentSettings`), Native Host / transport changes (`src/channel.js`, `src/bridge.js`, `scripts/*`), edits to `environment/tools/browser.md` without separate approval.
- Preserved: domain blocklist, password/masked-field exclusion, form/link origin checks, tab isolation, no network ports or Playwright.

### Acceptance checks

- [x] Clicks and keystrokes use CDP without enabling `Runtime` or activating the tab. Native scrolling uses `scrollBy`, with CDP wheel input for custom controls.
- [x] `chrome.debugger` stays attached across action sequences and detaches after 10 seconds of idle time (or immediately on release/close/block/stop).
- [x] Open Shadow DOM, same-origin `iframe` targets and CDN-redirected downloads work.
- [x] macOS Chrome after reload: upload and scheduling in YouTube Studio, scrolling in both directions, nested Shadow DOM clicks, iframe editing and two background Dashboard → Content transitions with the video list loaded.
- [ ] Windows Chrome: verify background input, scrolling and debugger release after idle.

## Research

### Current behavior and evidence

- `tools/browser/extension/content.js` — previously dispatched synthetic `PointerEvent`/`MouseEvent`/`KeyboardEvent` (`isTrusted: false`), restricted `press` to `Enter`/`Escape`, used `document.execCommand` for `contenteditable`, checked exact sibling index path `positionOf` in `matchesTarget`, and queried only top-level light DOM.
- `tools/browser/extension/workspace.js` — previously attached `chrome.debugger` only per `screenshot` and `upload`, used `Runtime.evaluate` in `upload`, rejected all non-`wait` commands while `tab.status !== 'complete'`, and checked only `referrer` origin for non-blob downloads.
- `docs/generated/hawk-build/builds/index.md` (`bld-20261230-hawkbrowser-files`) — `Page.startScreencast` keeps hidden tabs drawing during screenshots; `contentSettings` was rejected to avoid adding permissions.

## Project memory

- Path: `docs/generated/hawk-build/project.md`
- Status: unchanged — 2026-12-31

## Plan deviations

- `tools/browser/extension/sessions.js` needed no changes because action routing and the 1-second cooldown contract stayed unchanged.

## Delegated work

_None._

## Implementation iterations

- W1, W2 — session `chrome.debugger` manager with 10s idle auto-detach, CDP `click`/`type`/`press`/`scroll`/`upload` without V8 debug domains, open Shadow DOM + same-origin `iframe` traversal, SPA target verification, DOM-ready loading handling and CDN download matching — `check-syntax.mjs`, `check-security.mjs` and `npm test` pass.
- W3 — updated `local-content.test.js`, `local-workspace.test.js`, `local-mcp.test.js`, `tools/browser/README.md` and copied runtime to `~/.local/share/hawk-tools/browser` — `npm test` and `python3 -m unittest discover -s tests` pass; live Chrome check awaits extension reload and MCP restart.
- Review fixes (`rev-ffe934cf8b804b60b0e1ab638b5b6175`) — fixed `F1`–`F13` and `S1`–`S3` (serialized attach/detach and idle timers, Shadow DOM composed ancestor and form checks, cross-origin `press` guard, cross-realm prototypes, `download` blocked-referrer and subdomain matching, sandboxed `securityOrigin: 'null'`, upload cancel cleanup, test timer mock and `environment/tools/browser.md`) — `npm test`, `check-syntax.mjs`, `check-security.mjs` and `environment.py check` pass.
- Review fixes (`rev-d09ae9e70fc94d5a916b72f10cb1e6d3`) — fixed `F1`–`F13` and `S1`–`S3` (`formControls` without `form.elements`, `verifyType` post-click focus/writability + `date`/`time` `writable()`, stale idle timer ID check, unified `captureOnce` `try/finally` and persistent detach state, `download` `finalUrl` + HTTPS/port check, Shadow DOM/iframe CAPTCHA and `<slot>` text, `body`/`html` selectors, off-screen `scroll`, `closeOwnedTab`/`cdpClick`/`cleanupUpload` cleanup, `journal.js` CDP error mapping, `contenteditable="false"` clear, `clickTarget` helper and CDP test assertions) — `npm test`, `check-syntax.mjs`, `check-security.mjs` and `git diff --check` pass.
- Review fixes (`rev-66ca9a9761804ef39d8f95688dced6e8`) — fixed `F1`–`F11` and `S1`–`S3` (post-focus `press` origin/link recheck and capturing cross-origin `submit` guard across `window`, iframes and `ShadowRoot`s during CDP `click`/`Enter`, $O(D)$ flat-tree `closestComposed`, strict `allowedFrameIds` `securityOrigin`, narrow `wait` loading retry, `upload` `disabled`/`inert`/`framesConnected` guard, `scroll` hit-test against overlays/iframes/nested scrollers, `download` strict `clickCurrent` and `itemOrigin` block check, `attachTab`/`releaseDebugger` race fixes, `input[type="number"]` direct value rollback, Shadow DOM mock and `verifyClick` token lifecycle, `README.md` delay note, and `read`/`verifyClick`/`walkRoots` simplifications) — `npm test`, `check-syntax.mjs`, `check-security.mjs`, `git diff --check` and `doc-tool.py open` pass.
- Review fixes (`rev-66a614cfa80a4022865f001527749d7a`) — fixed `F1`–`F7` and `S1`–`S3` (capture+bubble `submit` guard including known `<form>`, centralized `cancelled`/`expired` abort+detach in `withTabDebugger` across `executeCdpPlan`/`startDownload`/`upload`, same-origin iframe `scope.root`/`scrollingElement` in `deepQuerySelectorAll` and `innerScroller`, `allowedFrameIds` gate on direct `upload` `contentDocument`, occlusion check before `checkLinkFor` in `click`/`download`, `SelectorError` -> `Invalid selector` without dead `document.querySelector` fallback, `number` in `README.md`, and removed unused `'Editor rejected input'` / `'hawkBrowserCursor'`) — `npm test`, `check-syntax.mjs`, `check-security.mjs`, `git diff --check` and `doc-tool.py open` pass.
- Review fixes (`rev-e83e8ad6bf1c4f1d8286c5add3c5c89a`) — fixed `F1`–`F3` and `S1`–`S2` (immediate debugger detach on pre-attach `screenshot`/`captureOnce` failures and `pageCommand` cancellation with local `!completed` guard, serialized `attachingTabs` `done` wait + `startDetach` through `detachingTabs`, `checkLinkFor` + `armSubmitGuard`/`disarmSubmitGuard` on `type`'s CDP click, extracted `checkFormTarget` helper in `press`, and removed unused `scroll` `before` field and duplicate error check in `clickTarget`) — `npm test`, `check-syntax.mjs`, `check-security.mjs`, `git diff --check` and `doc-tool.py open` pass.
- Review fixes (`rev-901129ef42914b07affb62b7e465cc0c`) — fixed `F1` (moved `select` after `checkFormTarget` so cross-origin form destination guard applies before mutating `<select>` or dispatching `input`/`change`) — `npm test`, `check-syntax.mjs`, `check-security.mjs`, `environment.py check`, `git diff --check` and `doc-tool.py open` pass.
- Review fixes (`rev-c629270c4c6a4b0ba26b590b6f07ef12`) — fixed `F1` and `S1` (checked `clickCurrent()` before and after `runScript('download')` in `startDownload`, added `current` predicate gating before/after `attachTab` and on completion in `withTabDebugger`, and removed redundant `dropOnFinish` plumbing across `upload`/`startDownload`/`executeCdpPlan`/`clickTarget`) — `npm test`, `check-syntax.mjs`, `check-security.mjs`, `git diff --check` and `doc-tool.py open` pass.
- Review fixes (`rev-ea1619d50bb94f08b037d750741abd0f`) — fixed `F1`–`F2` and `S1`–`S2` (`sameOriginDoc` checks `doc.defaultView?.origin || doc.location?.origin` for un-sandboxed `about:blank`/`about:srcdoc` iframes, `withTabDebugger` waits for `detachTab` and returns `abortResult` when `aborted` in `attachTab`/`run` catch paths, and extracted `unsafeActive` and `isScrollContainer` helpers in `content.js`) — `npm test`, `check-syntax.mjs`, `check-security.mjs`, `git diff --check` and `doc-tool.py open` pass.
- Review fixes (`rev-caed287becb5432c8ae11907242ca901`) — fixed `F1` (`innerScroller`, `scroll`, and `pickScrollPoint` use the owning `<iframe>` viewport rect and scroll the owning `<iframe>` into view instead of `scrollingElement` for same-origin iframe document scrollers) — `npm test`, `check-syntax.mjs`, `check-security.mjs`, `git diff --check` and `doc-tool.py open` pass.
- Review fixes (`rev-cd90c3d0a4cd4540a7f1e312c9d3379b`) — fixed `F1` (`innerScroller` includes `scope.root` only when it is `scope.doc.body` or `scope.doc.documentElement`, avoiding `getComputedStyle(ShadowRoot)` inside same-origin iframes) — `npm test`, `check-syntax.mjs`, `check-security.mjs`, `git diff --check` and `doc-tool.py open` pass.

## Findings

_Not finalized._
