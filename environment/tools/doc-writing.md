# Writing docs

<!-- Packaged from docs/doc-writing.md "Core rules"; edit there and run scripts/sync-agent-instructions.py --write. -->
- One topic per doc, said in its first line; headings, lists and tables, not running prose.
- Each fact lives in one place; elsewhere link to it. Never copy text, fields, values, versions, paths or names that can
  be read from code or tool output; name the class, file or command they come from.
- Write a check as what was run and its result: `unit tests pass`, `` `sync --check` fails``. No counts, durations,
  versions or command output; quote output only to explain a failure in a report.
- Before adding, update the doc that already covers the topic; delete what became outdated instead of adding a
  correction beside it.
- Plain words, as few as the point needs: no shorthand, and no bare IDs without a few words on what they mean.
- Link only where the reader must go next; no "for reference" link lists.
- Keep history only where it explains the current state (why it was chosen, what was tried and failed); no changelog
  or history for its own sake.
- Close the docs with the work: when work or a decision is finished, update the docs it settled in the same turn.
  Decisions live in the decision log, the one source of truth; area docs and plans cite its row IDs.
<!-- End of packaged section. -->
