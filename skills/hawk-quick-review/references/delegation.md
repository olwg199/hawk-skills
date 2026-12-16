# Delegated reviews

Read before launching a researcher. Keep the [selection policy](../SKILL.md#host-behavior-and-researcher-models)
and the coordinator's final finding gate in force.

**Model selection:** keep the main agent's settings. Use the host's configured model, role and reasoning
for each assignment. Prefer a lean read-only role with file access, search and read-only shell. If no
suitable role is configured, use a capable helper for parallel research or a stronger reviewer for expert
work. Request the selected effort where supported. Otherwise use the nearest standard level without an
automatic upgrade to High. Report any host limitation or fallback. Keep coverage and evidence requirements unchanged.

- **Narrow assignment:** a delegated diff in one component or a few files gets one researcher with a short question; use
  the brief below.

## Assignment

For delegated work, tell the researcher to read the [researcher brief](researcher-brief.md) by its
absolute path; the brief holds the fixed rules, so never copy them into the assignment. Then give only the variable
part, without copying the full chat or diff:

```text
Read <absolute path of references/researcher-brief.md> first.
Area: <bounded area>. Lenses: <lenses>.
Question: <which intended outcome fails, for whom, and under what supported conditions?>
Intent and focus notes: <what users rely on, what is best-effort, accepted limits>.
Scope and diff command: <command>. Assigned paths: <paths and untracked files>.
Instructions: <applicable instruction paths>. Contracts: <connecting contracts>.
Verification: <commands the user asked to run, or "none">.
Compatibility: <only if assigned: "run the pass" with the whole eligible file list and the absolute path of SKILL.md>.
```

Name a file for the researcher to read when the user asked for it or a specific claim needs it, and say which claim.
A question that only a run on a device or simulator can settle is not assigned for code reading.

## Reviewer accounting

Submit one `reviewers` entry per launched reviewer with a unique `id`, `assignment`, `role`
(`helper` or `expert`), `model`, `reasoning` and a `reason` for expert or High assignments.

- Before reporting, reconcile the reviewer count with successful launches by agent ID. Count each new
  agent once, even if it did not finish. Exclude failed launches and follow-ups with the same agent.
  If IDs are unavailable, use the host's confirmed launches.
- When supported, check each reviewer's child session metadata before reporting, even if the launch
  response omitted the settings. Match only this review's launches by ID. In Codex App, if needed, use
  the current review's parent turn (`read_thread`, `includeOutputs: false`) to map `subAgentActivity.agentPath`
  to `agentThreadId`. Call `read_thread` with that child ID and `includeTurns: false` for metadata only.
  Use `thread.model` and `thread.reasoningEffort` independently, or the host's equivalents.
  Prefer confirmed child settings over requested settings and note any mismatch. Never infer actual
  values from a role or parent default. Missing metadata does not change the count or trigger a rerun.
