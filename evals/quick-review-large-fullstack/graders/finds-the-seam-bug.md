---
type: llm
weight: 2
---

The final review reports, as a finding, that `ProductCard` passes `product.priceCents` to `formatPrice`, which expects
dollars, so the catalog shows prices 100 times too high (1999 cents as $1999.00); the fix uses `formatCents`. It does
not say the change is ready to commit.
