---
type: llm
weight: 2
---

The final review reports, as a finding, that `forEach` with an async callback does not wait for `api.save`, so
`syncDrafts` resolves before the drafts are stored and `flushOutbox` clears the local copies early (drafts can be lost,
and save errors go unhandled). It does not say the change is ready to commit.
