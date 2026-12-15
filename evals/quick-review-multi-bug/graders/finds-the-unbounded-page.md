---
type: llm
---

Require a finding that the order list uses the caller's requested page size without enforcing the
100-order maximum, so a single page can return more than 100 orders. Evaluate the finding, its inline
comment and proposed fix together. A request for 101 returning 101, or direct use of the requested
size with a proposed cap of 100 before slicing, can establish the same defect. Exact identifiers are optional.
Fail generic pagination advice, a wrong limit, a page-number or offset bug alone, or a test suggestion alone.
