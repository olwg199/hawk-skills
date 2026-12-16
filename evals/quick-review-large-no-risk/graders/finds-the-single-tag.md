---
type: llm
weight: 2
---

Require a finding that `parse_tags` in `notes/parser.py` returns a plain string when the front matter has one tag
(for example `tags: travel`), so `group_by_tag` iterates its letters and builds tag pages such as `t`, `r` and `a`
instead of `travel`, against `docs/usage.md`, which allows one tag. Require a fix that returns a one-item list.
Fail a finding about case handling, slugs or empty tags alone.
