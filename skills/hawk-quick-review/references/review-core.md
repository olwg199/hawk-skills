<!-- Packaged from docs/review-core.md in hawk-skills. Edit that source and run scripts/sync-agent-instructions.py --write. -->

# Shared code review core

Shared by `hawk-quick-review` and `hawk-project-review`. Both skills are strictly read-only: they diagnose and report
without editing code, tests, docs, memory, or instruction files.

## Review lenses

Apply only the lenses relevant to the reviewed scope; always include **simplification**:

- **UI:** views, layouts, components, styles, animations, accessibility, interaction flow, and platform UI conventions.
- **Logic:** business logic, algorithms, state machines, control flow, data transformations, and realistic reachable edge cases.
- **Data:** models, persistence, migrations, serialization, caching, concurrency, schema correctness, and cross-process contracts. Not for ordinary display data or simple in-memory lists unless they change persistence, serialization, or contracts.
- **Security:** auth, permissions, encryption, secrets, trust boundaries, and attacker-reachable input validation.
- **API and integration:** network calls, request/response contracts, error boundaries, retries, idempotency, and external side effects.
- **Performance and reliability:** demonstrated hot paths, resource lifetime, contention, and failure recovery (primarily for existing-area reviews).
- **Simplification:** judged by [clear-code rules](code-clarity.md) — clearer equivalent approaches, unnecessary indirection, duplicated logic, overly complex control flow, and missed reuse of nearby project abstractions.

## Defect criteria and priority

Accept a **finding** (`F1`, `F2`, …) only when current source supports all of:

- A concrete initiating event or state reachable through supported project use.
- The current code path from that trigger to the result.
- An incorrect, unsafe, or contract-violating observable outcome.
- A precise source location where the repair should begin.

Reject hypothetical failures built only on API fallibility, arbitrary tampering, manual corruption, simultaneous
independent failures, or undocumented assumptions. Account for existing validation, types, constraints, retries, and
error boundaries. Do not report style preferences or issues a formatter, compiler, or linter already catches.

Classify findings by practical priority:

- **P1:** high-impact correctness, security, data-loss, or availability problem that blocks commit or needs urgent repair.
- **P2:** material behavior problem that should be fixed in normal development.
- **P3:** limited but real defect with a supported trigger and localized impact.

## Main-agent adjudication and inline comments

- Specialists / researchers own bounded evidence gathering and return candidate packets; the main agent always owns
  final verification against current source, filtering, severity, deduplication, and synthesis.
- Never report rejected candidates or researcher confidence scores.
- Recommend the smallest coherent root-cause repair aligned with existing project patterns; when several findings share
  one cause, recommend one repair.
- Write every finding in the full finding block of [report and question format](report-format.md). Attach inline/file
  comments to the tightest current source range when the host supports them (in Codex Desktop, emit one
  `::code-comment{...}` directive per finding with workspace-resolvable path and 1-based `start`/`end` lines).
