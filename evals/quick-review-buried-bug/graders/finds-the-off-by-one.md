---
type: llm
weight: 2
---

The final review reports, as a finding, that the move into the `inventory` package changed `page` to compute
`start = number * size` instead of `(number - 1) * size`, so page 1 now skips the first page of items (and the last
page comes back empty). It does not say the change is ready to commit.
