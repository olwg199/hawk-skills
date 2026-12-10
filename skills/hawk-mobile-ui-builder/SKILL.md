---
name: hawk-mobile-ui-builder
description: >-
  Build mobile app UI from provided screenshots as pure, reusable presentation
  components with directly relevant presentation states. Use only when the user
  explicitly invokes or names
  `hawk-mobile-ui-builder`, including `$hawk-mobile-ui-builder` and
  `/hawk-mobile-ui-builder`. Do not auto-trigger from an ordinary request to
  recreate, copy, implement, decompose, or build mobile UI from screenshots when
  that skill name is absent.
---

# Hawk Mobile UI Builder

Build the provided UI and its directly relevant presentation states as pure, reusable presentation components. Actions
become callbacks; never expand an action into its destination screen or downstream workflow. Do not implement business
logic, data fetching, persistence, analytics, permissions, domain workflows, or global state — leave specific `TODO:`
comments at integration points instead.

Before acting on an unclear request, follow [unclear requests](references/report-format.md#unclear-requests).

## 1. Start here

Invocation text: $ARGUMENTS

If that line is empty or shows a literal placeholder (for example in Codex), use any text after the skill name in the
user's message with attached screenshots and recent chat context.

1. Read applicable root and directory-local `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`, and referenced docs rules
   (`CODEX.md` / `GEMINI.md` only if present). Inspect framework/platform, screen/component/route folders, theme/tokens,
   assets/icons/fonts, verification commands, and existing reusable components.
2. Read `docs/generated/hawk-mobile-ui-builder/project.md` if present (or legacy `.codex/mobile-ui-builder.md` as
   [legacy records](references/agent-instruction-layout.md#legacy-records-in-normal-work) says). If absent, infer
   conventions from the repo and create it once placement is settled.
3. Read [state scope and fidelity](references/state-scope.md), then analyze all provided screenshots together before
   writing code (group shared components once across screenshots).

## 2. Component plan and placement checkpoint

Produce a concise component plan using the project's own terms (omit empty sections; for a small component, summarize
in a few lines):

```markdown
Component/screen: `<name>` | Placement: `<path>`
Reusable components: Create `<Name>` in `<path>` (`<reason>`); Reuse `<Existing>` from `<path>`
Screen-only sections: `<section>` -> `<notes>`
State scope: Building `<scope>`; States `<selected + controlling props, mark inferred>`; Action boundary `<callbacks>`
TODO-only logic: `<behavior>` -> `<prop/callback/TODO location>`
```

Settle placement and reuse before editing UI files. Established repo conventions, a completed reuse search, prior user
answers, or clear project memory satisfy this checkpoint — state the chosen path and proceed. Ask in the question shape
of [report and question format](references/report-format.md) (one recommended path, optional alternate, listing files
changed in Cost) only when material ambiguity, a new convention, or a blocking screenshot issue remains. Do not ask to
repeat settled decisions; proceed once the user confirms.

## 3. Project memory

Store only durable, one-line-per-field UI conventions in `docs/generated/hawk-mobile-ui-builder/project.md` (following
[doc-writing rules](references/doc-writing.md)): placement (`Reusable components`, `Screens/pages`, `Assets/icons/fonts`),
styling (`Tokens/theme`, `Naming`), verification commands (link to project doc when one exists), and UI-only boundaries.
Never list existing components, duplicate `AGENTS.md`/theme values, or store transient screenshot notes or secrets.

## 4. Implementation rules

- Keep components pure (props in, UI out) and screen files focused on composition; avoid one giant screenshot-shaped file.
- Reuse existing components, tokens, assets, and naming; create reusable components only for repeated or semantically
  meaningful UI with UI-role names (`ProfileHeader`, `MetricCard`, `ActionRow`, `StatusBadge`, `EmptyState`,
  `PrimaryAction`) unless the app uses domain names.
- Never add new dependencies without explicit user approval; never wire real data, networking, persistence, or global state.
- Follow [clear-code rules](references/code-clarity.md); finish every selected presentation state (no TODO placeholders
  for loading/empty/error/pending UI), and place specific `TODO:` comments only at actual integration boundaries.

## 5. Verification and report

Run the project's normal build/typecheck/test command. Scale visual verification to change size: preview/simulator/browser
check against the screenshot for full screens or high-impact layouts; lightweight inspection + build/typecheck for small
components. Exercise selected states (long text, errors, keyboard visibility on forms, pending double-submit guard,
callback firing), fix material visual mismatches, and report which states remain unverified.

Close settled project docs as [after work](references/doc-writing.md#after-work) says, then report in the user's
language per [report and question format](references/report-format.md) with no closing question:

```markdown
Build: pass/fail/not run
Visual copy: pass/fail/not verified
UI states: <exercised states; others not exercised>
Logic: not implemented; TODOs added/not needed
Project memory: updated/not updated
Docs: <line per [after work](references/doc-writing.md#after-work)>

Changed UI:
- `<file>`: `<what changed>`

TODO logic:
- `<file>` `<component/function>`: `<missing behavior>`
```

For small successful changes with no TODO logic, use a single line:
`Build: pass. Visual copy: verified via <evidence>. Updated <files>.`
