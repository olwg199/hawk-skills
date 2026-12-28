# Delegated fixes

Apply the [scope and decision rules](../SKILL.md#scope-and-decisions) to every assignment.

1. Give every implementation agent its review-item IDs, owned paths, relevant local context, constraints to preserve,
   the rules of steps 1, 3 and 4 in `Scope and decisions`, and these rules:
   - edit only owned paths, and a test file only when it is among them for a finding;
   - never weaken assertions or add new tests;
   - leave tests, typechecks, linters, builds, commits and shared planning or output files to the coordinator;
   - return control before expanding the edit scope, and return an item to the coordinator instead of asking the user.
2. Allow parallel writers only when each agent has exclusive paths. Otherwise, use agents for focused investigation and have the coordinator apply the edits sequentially.
3. Continue independent repairs on unassigned paths while agents work. If nothing independent remains, wait.
   Integrate all results and resolve conflicts before starting combined verification.
