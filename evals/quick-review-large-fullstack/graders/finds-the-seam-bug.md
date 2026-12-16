---
type: llm
weight: 2
---

Require both a finding that the catalog displays prices 100 times too high and a recommendation
to use `formatCents` on the original cents. Evaluate the finding, fix, inline comment and numeric
examples together. An example such as $1999.00 instead of $19.99 establishes the factor.

In ProductCard the current call is `formatPrice(product.priceCents)`. Recommending "use formatCents"
at this call is sufficient to keep its existing argument. Do not require the argument to be repeated
or a code snippet. A test idea alone or a mention of the helper without recommending it is insufficient.
Fail manual conversion at the call site, a wrong conversion or expected value, or approval to commit.
