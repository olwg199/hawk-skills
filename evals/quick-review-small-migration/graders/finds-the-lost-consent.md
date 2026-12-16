---
type: llm
weight: 2
---

Require a finding that `migrations/003_rename_email.sql` copies users into the new table without
`marketing_opt_in`, so the column falls back to its default 0 and every user who opted in loses that consent
(newsletter recipients become empty). Require a fix that copies `marketing_opt_in` in the `INSERT ... SELECT`.
Fail a finding about the rename itself, the unique index, or a generic "migrations are risky" warning.
