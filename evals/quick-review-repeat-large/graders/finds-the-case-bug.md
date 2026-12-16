---
type: llm
weight: 2
---

Require a finding that `parse_tags` in `notes/parser.py` no longer lowercases a single tag, so `tags: Travel` and
`tags: travel, food` produce two different tags and two tag pages, against `docs/usage.md`, which says tags are
case-insensitive. Require a fix that lowercases the single tag too. Fail a finding about slugs or empty tags alone.
