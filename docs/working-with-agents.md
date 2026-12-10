# Working with Codex, Claude Code and Antigravity

All three agents use the same project instructions, laid out as the
[shared specification](agent-instruction-layout.md) says.

## Knowledge and agent compatibility

- **Startup rules:** [AGENTS.md](../AGENTS.md), imported by [CLAUDE.md](../CLAUDE.md); see
  [startup instructions](agent-instruction-layout.md#startup-instructions).
- **Area guidance:** [authoring conventions](project-rules.md) for skill and README changes.
- **Knowledge:** human docs in `docs/`, skill records in `docs/generated/<skill>/`
  ([legacy records](agent-instruction-layout.md#legacy-records-in-normal-work)).
- **Skill usage:** source under `skills/hawk-*/`, installed with the [installer](../README.md#install).
- **Handoff:** status and next steps live in the owning plan or record; resume with "Continue the next item of
  <record or plan path> that is not done." No separate handoff files.
- **Concurrent work:** each agent gets exclusive paths, or agents work one after another; one coordinator edits
  shared docs, records and instructions.
- **Review:** hawk-quick-review checks all three agents as the [review gate](agent-instruction-layout.md#review-gate)
  says.

## Documentation and migration

Use `hawk-docs` for docs. Instruction layout and [record migration](agent-instruction-layout.md#record-migration) run
only on an explicit request, for example `/hawk-docs Migrate the Hawk records to docs/generated` (`$hawk-docs` in
Codex).

## Maintaining these skills

Edit `docs/agent-instruction-layout.md`, `docs/report-format.md`, `docs/review-core.md`, `docs/rules-comparison.md`, `docs/doc-writing.md` or
`docs/code-clarity.md` once, then run `python3 scripts/sync-agent-instructions.py --write` to package them into the skills that use them
(the layout into Build, Docs, Mobile UI Builder and Quick Review, the report format into every skill, the review core into Project Review and Quick Review, the rules comparison into
Environment Setup and Project Rules Review, the doc-writing rules into Build, Docs, Fix Review Findings, Mobile UI Builder and Quick Review, the clear-code rules into Build, Fix Review Findings, Mobile UI Builder, Project Review and Quick Review, and
some sections between marker lines into the global rules: the "Length" section of the report format into `environment/rules.md`,
and the "Core rules" sections of doc-writing and clear-code rules into `environment/tools/`, which agents read before writing docs or code).
Run `python3 scripts/sync-agent-instructions.py --check` to detect drift.
Each installed skill contains its own copy and has no dependency on the other.

Validate skill metadata with the active Skill Creator's validator. A skill that runs only when its name is given ("explicitly invokes or names") says so in its
description (Claude Code and Antigravity read only that) and sets `policy.allow_implicit_invocation: false` in `agents/openai.yaml`
for Codex; SKILL.md frontmatter keeps only portable keys. Check actual local links
and run `git diff --check`. Inspect host loading separately when relevant;
file inspection alone does not establish runtime execution.

For installation or newly added skills, use the [installation guide](../README.md#install)
or the existing update skill's local mode, then start/reload the agent session.
