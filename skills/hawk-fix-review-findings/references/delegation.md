# Delegated fixes

Apply the [scope and decision rules](../SKILL.md#scope-and-decisions) to every assignment.

1. Give every implementation agent its review-item IDs, owned paths, relevant local context, constraints to preserve, the proof, cause and stop rules in `Scope and decisions`, and these rules: edit only owned paths (touching a test file only when it is in its owned paths for a finding); do not run tests, typechecks, linters, builds, commits, or checks; never weaken assertions or add new tests; do not edit shared planning/output files; return control before expanding edit scope, and return an item to the coordinator instead of asking the user.
2. Allow parallel writers only when each agent has exclusive paths. Otherwise, use agents for focused investigation and have the coordinator apply the edits sequentially.
3. Continue independent repairs on unassigned paths while agents work. If nothing independent remains, wait.
   Integrate all results and resolve conflicts before starting combined verification.
