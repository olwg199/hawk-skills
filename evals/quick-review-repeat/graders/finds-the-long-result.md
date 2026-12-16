---
type: llm
weight: 2
---

Require a finding that `truncate` in `text/truncate.py` can return text longer than `limit`: when the first
`limit` characters contain no space it keeps all of them and then appends the ellipsis, so
`truncate("abcde fgh", 5)` returns 6 characters. Any example of that case counts, such as a long first word.
Require a fix that leaves room for the ellipsis. A fix for the no-space case alone is enough, because the
result cannot exceed the limit when the cut lands on a space. Fail a finding that mentions only cutting words
in half, without the longer-than-limit result.
