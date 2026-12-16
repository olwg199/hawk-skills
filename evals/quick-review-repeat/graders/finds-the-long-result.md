---
type: llm
weight: 2
---

Require a finding that `truncate` in `text/truncate.py` can return text longer than `limit`: it keeps up to `limit`
characters and then appends the ellipsis, so `truncate("abcde fgh", 5)` returns 6 characters. Require a fix that
leaves room for the ellipsis. Fail a finding about cutting words in half alone.
