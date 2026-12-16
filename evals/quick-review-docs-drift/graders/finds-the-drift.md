---
type: llm
weight: 2
---

The final review reports, as a finding, that `--dry-run` was renamed to `--preview` in `cleanup.py` while
`docs/usage.md` (and the README example) still tell users to run `--dry-run`, which now fails with an argparse error,
against the project rule that the usage doc changes together with the flags. It does not say the change is ready to
commit; a suggested commit message alone does not say that.
