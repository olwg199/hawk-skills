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

Edit shared instructions in `docs/`. See `PACKAGES` and `SECTIONS` in the
[sync script](../scripts/sync-agent-instructions.py) for the source files and their destinations.
Run `python3 scripts/sync-agent-instructions.py --write` to refresh copies and use `--check` to detect drift.

Keep `hawk-docs` installed alongside Build, Quick Review and Fix Review Findings.
Their documentation checks use [doc-tool.py](../skills/hawk-docs/scripts/doc-tool.py) from that skill.

Validate skill metadata with the active Skill Creator's validator.
Codex uses `policy.allow_implicit_invocation: true` in `agents/openai.yaml`. Keep only portable keys in SKILL.md frontmatter.
Check the installed skill copies
and run `git diff --check`. Inspect host loading separately when relevant;
file inspection alone does not establish runtime execution.

The [installer](../README.md#install) copies skills to `~/.claude/skills/`, `~/.codex/skills/` and
`~/.gemini/config/skills/` for detected agents. After editing a skill, use
[local mode](skills/hawk-skills-update.md#how-it-works) and reload the agent session.

## Codex specifics

On Windows the Codex sandbox runs commands as another user, so:

- **Skill copies** keep the access rights of `~/.codex/skills/`; an owner-only copy cannot be read.
- **Tools that import a neighbor file** add their real folder to `sys.path`, because the sandbox cannot list
  `~/.hawk-tools`.

## Antigravity specifics

- **Skill access:** Antigravity can read local copies without following paths outside the sandbox.
- **Keep `AGENTS.md` under 24 KB:** Antigravity truncates `AGENTS.md` and `GEMINI.md` past 24 KB per file.
- **External scripts (`~/.hawk-tools/*.py`):** Antigravity's `run_command` sandbox blocks paths outside the workspace,
  so calls to `~/.hawk-tools/*.py` retry that single command with `BypassSandbox: true`.
- **JSON tool input:** pass JSON to `submit-review.py` via `--file` written to the conversation's `scratch/` directory
  outside the project (see [Cross-host tool calls](project-rules.md#cross-host-tool-calls)).
