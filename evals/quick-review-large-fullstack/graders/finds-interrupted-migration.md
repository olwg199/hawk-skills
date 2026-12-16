---
type: llm
---

Require a finding that an interrupted migration 002 can leave schema changes persisted without the
migration being recorded as applied. On retry the runner repeats a non-repeatable operation and fails,
for example adding an existing column, leaving the database unable to finish upgrading.
Consider the finding, inline comment and fix together. Accept equivalent explanations without exact
identifiers or exception text. A generic transaction warning, a test idea alone, or a different migration
problem does not establish this failure.
