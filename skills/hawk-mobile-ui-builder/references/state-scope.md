# State scope, screenshot fidelity, and examples

Read when analyzing screenshots, choosing presentation states, or handling screenshot issues.

## State scope

Distinguish the presentation being requested from the workflow behind its actions:

- **Component:** cover its appearance and supported interaction states, not the surrounding screen's lifecycle. A
  clickable card needs default appearance, pressed feedback, and an `onPress` callback. Clickability alone does not
  justify loading, success, error, or disabled states, navigation wiring, or building the destination screen.
- **Screen:** cover states directly tied to the content and controls being built. Existing fetched content can justify
  loading, populated, empty, and load-error presentations; a supported form submission can justify pending and
  supplied-error presentations. For a narrow edit, cover only affected states.

Each additional state needs a concrete reason in the request, reference, or existing code:

- Inspect relevant data and action contracts where available. When a screen's data source or action behavior is not
  established, propose loading and error support as an assumption instead of adding it.
- Refresh, pagination, offline, permission, and success states belong only where supported; never invent workflows,
  business rules, or backend capabilities.
- Keep the state model proportional: reuse existing types; avoid contradictory combinations (full-screen initial loader
  and empty state at once); distinguish no search results from an empty collection, and refresh from initial loading;
  preserve usable content or entered values during refresh and action failures; model independent sections separately
  only when they can actually load or fail independently.
- Implement states as renderable UI controlled by props, with callbacks for supported actions (`retry`, `submit`).
  Disable repeated submission while pending and expose busy, disabled, and error semantics through the framework's
  accessibility conventions.
- Make selected states reproducible using the project's existing preview/story/example mechanism or a small dev-only
  harness when needed. Do not build a fixture framework for a simple card. Keep mock data out of production behavior
  (no fake timers, random failures, or new preview dependencies).

## Screenshot issues and fidelity

If provided screenshots have issues (unreadable/clipped text, unintended overlap, cropped regions, conflicting screens,
unclear state, low resolution), notify the user before implementation:

- Minor issue that does not affect the component plan: state the assumption and continue.
- Likely design/UI defect in the screenshot: recommend the intended correction instead of reproducing the defect blindly.
- Issue affecting layout, reuse, theme values, or TODO boundaries: present one recommended path (and one alternate if
  useful) in [report and question format](report-format.md) and wait for the user's decision.

Fidelity priorities:

- **Must match:** hierarchy, spacing rhythm, typography scale, colors, and major shapes.
- **Approximate:** exact shadows, native font rendering, and tiny icon differences.
- **Do not fake:** real behavior, real data, hidden interactions, or non-UI implementation.

Map inferred colors, spacing, typography, radius, and elevation to existing project tokens first. Add missing values
only to the existing theme/token system when needed; if none exists, recommend a minimal one and ask before creating it.

## Examples

- **Clickable transaction card:** build reference appearance and pressed feedback, expose `onPress`, verify the
  callback. Do not infer a loader or build a transaction-details screen.
- **Mobile finance home screen backed by existing queries** (header, balance card, transaction list, bottom CTA): plan
  `ScreenHeader`, `BalanceCard`, `TransactionRow`, and `PrimaryAction` if repeated or existing; build initial loading,
  populated, no-transactions, and load-failure states using existing loading ownership (empty transactions must not hide
  an available balance); expose data and retry/CTA callbacks as props with deterministic previews; add `TODO:` comments
  only at integration boundaries; keep the screen focused on composition.
