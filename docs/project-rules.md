# Skill authoring and documentation conventions

- Essential project-wide rules live in `AGENTS.md` and are imported by `CLAUDE.md`. This file contains the detailed guidance to read for skill authoring and README work.
- The README is a short catalog: one table row per skill (link and one line), then install. Each skill's human page is `docs/skills/<skill>.md` (what it is for, when not to use it, what it writes, how to call it, a link to its `SKILL.md`); never retell `SKILL.md` there, and never put a README inside a skill folder, which agents load. Order the rows by development lifecycle: general build work, specialized build work, docs, review, then review remediation, with update and environment skills last.
- Shared docs packaged into the skills are edited once in `docs/` and synced as [maintaining these skills](working-with-agents.md#maintaining-these-skills) says; `--check` must pass before readiness. Skill output templates set a report's sections and `report-format.md` how it is written; skill record formats set a doc's sections and `doc-writing.md` how it is written.
- Each skill reads one early `Invocation text: $ARGUMENTS` line. If it is empty or literal (as in Codex), use the entire request. Strip the skill name only when it starts the request as a command. Without the placeholder, Claude Code appends `ARGUMENTS:` after the whole skill, far from the rules that use it. Do not add `argument-hint` or other Claude-only frontmatter keys: both skill-creator validators reject keys outside `name`, `description`, `license`, `allowed-tools`, and `metadata`.
- Do not shorten a skill's text only to save tokens: an agent reads it once per run, so the saving is a few percent,
  and a compressed rule can drop a behavior (decided 2026-12-16, after a shortened finding gate lost bug findings in
  the evals). Remove real duplicates only. Add a rule for an eval failure only when it repeats in at least 2 of 3
  runs.
- A tool in `tools/` that takes JSON or other structured text must also read it from a file (`--file`,
  through `read_input` in `tools/review_report.py`), and the skill text must name that way: Claude Code refuses
  a command that contains JSON, so stdin alone works in Codex and fails there. In a skill's `allowed-tools`
  write the rule as `Bash(python *<tool>.py*)` and `Bash(python3 *<tool>.py*)`; a rule with a quoted `"$HOME"`
  path does not match. Before a commit that adds or changes a tool call in a skill, ask the owner to run one
  eval case that uses it with `--provider claude`.
- [Live evals](evals.md) cover review and fix behavior. They use the selected provider’s plan limits and require the owner’s explicit request.
