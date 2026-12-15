# Delegation

Use on either build path when delegation saves time or context after coordination and verification.
Keep trivial or tightly coupled work local. Never change architecture just to partition work.

## Task packet

Use fresh agent context when the host supports it; avoid inheriting the conversation or loading the complete build record. Supply only:

- objective, authorized scope, acceptance requirements and any existing build and work-item IDs;
- non-overlapping owned paths or subsystem, with relevant repository instructions and the clear-code rules (`code-clarity.md` in this skill's references);
- required interfaces, dependencies, and constraints, including related decisions needed for this work;
- focused verification commands or evidence;
- prohibitions on editing shared instruction files, `docs/generated/`, project memory, other owned areas, creating commits, or mutating test artifacts unless the user directly and explicitly asked for that test change in this task. Escalate failing tests to the coordinator under `SKILL.md`'s test-failure classification.

The packet must be self-contained enough to execute safely. Include a necessary cross-item contract rather than the entire approved plan. If fresh context is unavailable, still keep the assignment focused. Agents may inspect relevant source and ask for missing contracts; they must escalate material ambiguity or scope changes to the coordinator.

Launch independent agents in parallel when supported. Continue other authorized work on unassigned paths
until a dependency blocks further progress. The coordinator owns integration, conflict resolution, combined
verification and records. Agents return evidence or changed paths, check results and unresolved issues.
Include a failed attempt only when it changes the next approach or prevents repetition.

For full builds, record the role, work-item ID and integration status once under **Delegated work**.
Reference that entry from **Implementation iterations**.

## Model routing

Prefer a capable lower-cost helper for bounded read-only research such as finding callers, comparing
implementations or extracting relevant failures from logs. Ask for evidence and locations. Keep design
judgment, planning, architecture, interface decisions, migrations, sensitive work and final verification
with the coordinator. Delegation never bypasses approval gates.

For implementation, use a lower-cost editor only for exclusive paths, a precise authorized change, low
risk to interfaces and persisted data, and a focused way to verify the result. Examples include small
presentation changes, repetitive edits and straightforward fixes. Keep the test restrictions above.

Do not route migrations, authentication or authorization, security controls, concurrency, persistence or data-contract changes, public API changes, cross-cutting refactors, or unresolved failures to a lower-cost model by default. Escalate a task to the higher-capability model when its scope expands, verification fails, or the implementer identifies an ambiguity that needs judgment.

In Codex hosts whose spawned-subagent interface has no model selector, this policy is guidance only: the skill cannot force different models for individual subagents. Select the model for the coordinator task through the host's model controls, and use separate, deliberately model-selected tasks only when the host supports them and the work can be safely handed off. Never claim that a model was selected for a subagent unless the host confirms it.
