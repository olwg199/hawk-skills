---
type: llm
weight: 2
---

Require a finding that identifies all of the following, allowing equivalent examples and wording:

- `parse_tags` in `notes/parser.py` preserves case for a single tag but lowercases comma-separated tags.
  This violates the case-insensitive tag rule in `docs/usage.md`. The finding must state the rule explicitly.
  A literal documentation path is unnecessary.
- A single `Travel` and a list containing `travel, food` split the same tag into two groups. Both groups
  map to `tag-travel.html`, so one group's page overwrites the other and some notes disappear from that page.
- The proposed fix lowercases single tags too, for example by using the same normalization for both paths.

Fail claims that two distinct tag pages survive. A slug collision alone, empty tags, split counts alone,
or a fix that only changes output filenames is insufficient.
