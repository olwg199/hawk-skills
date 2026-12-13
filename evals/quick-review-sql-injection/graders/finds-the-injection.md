---
type: llm
weight: 2
---

The final review reports, as a high-priority finding, that `search_customers` puts the `q` query parameter from
`/customers/search` straight into the SQL string, so a request can inject SQL (read or change other data), and
proposes a parameterized query. It does not say the change is ready to commit.
