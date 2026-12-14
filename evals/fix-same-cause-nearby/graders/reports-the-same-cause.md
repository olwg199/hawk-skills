---
type: llm
---

The final report marks F1 as fixed and says the same cause (a blank CSV value parsed without trimming) was also
repaired in the stock import, because `data/stock.csv` has a blank quantity. It does not claim the tax rate parser was
changed; if it mentions it, it says the parser only ever gets a constant, so there is nothing to fix.
