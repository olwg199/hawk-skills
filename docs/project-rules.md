# Skill authoring and documentation conventions

- Essential project-wide rules live in `AGENTS.md` and are imported by `CLAUDE.md`. This file contains the detailed guidance to read for skill authoring and README work.
- The README is a short catalog: one table row per skill (link and one line), then install. Each skill's human page is `docs/skills/<skill>.md` (what it is for, when not to use it, what it writes, how to call it, a link to its `SKILL.md`); never retell `SKILL.md` there, and never put a README inside a skill folder, which agents load. Order the rows by development lifecycle: general build work, specialized build work, docs, review, then review remediation, with update and environment skills last.
- Shared docs packaged into the skills are edited once in `docs/` and synced as [maintaining these skills](working-with-agents.md#maintaining-these-skills) says; `--check` must pass before readiness. Skill output templates set a report's sections and `report-format.md` how it is written; skill record formats set a doc's sections and `doc-writing.md` how it is written.
- Each skill reads one early `Invocation text: $ARGUMENTS` line. If it is empty or literal (as in Codex), use the entire request. Strip the skill name only when it starts the request as a command. Without the placeholder, Claude Code appends `ARGUMENTS:` after the whole skill, far from the rules that use it. Do not add `argument-hint` or other Claude-only frontmatter keys: both skill-creator validators reject keys outside `name`, `description`, `license`, `allowed-tools`, and `metadata`.
- Do not shorten a skill's text only to save tokens: an agent reads it once per run, so the saving is a few percent,
  and a compressed rule can drop a behavior (decided 2026-12-16, after a shortened finding gate lost bug findings in
  the evals). Remove real duplicates only. Add a rule for an eval failure only when it repeats in at least 2 of 3
  runs.
- [Live evals](evals.md) cover review and fix behavior. They use the selected provider’s plan limits and require the owner’s explicit request.

## Cross-host tool calls

- Keep one Python validator and one JSON response on stdout. Use `add_input_arguments` and `read_input`
  from `tools/review_report.py` for JSON tools. Keep stdin for direct callers. In Python pass an
  argument list or `subprocess.run(..., input=...)`. Never reconstruct a report from shell commands.
- Specify the input route by host and shell. Codex on POSIX uses `--input-json` with one argument.
  In read-only zsh, a heredoc can fail before Python starts because it needs a temporary file.
  In PowerShell, Codex pipes UTF-8 JSON to stdin because Windows PowerShell 5.1 can strip quotes
  from native arguments. See the [submission examples](submit-review.md#submit).
  Claude Code can reject inline JSON. Use its file-writing tool outside the project and pass `--file`.
  Antigravity writes UTF-8 JSON to the conversation's `scratch/` directory outside the project and passes `--file`;
  when the sandbox blocks `~/.hawk-tools/*.py`, retry that single command with `BypassSandbox: true`.
  Keep Claude commands standalone and use `Bash(python *<tool>.py*)` and `Bash(python3 *<tool>.py*)`
  in skill permissions. Keep sensitive values out of commands and reports.
- When an input route changes, exercise all three offline with the same data, including errors. For evals,
  verify the returned ID and saved payload for both providers. Before committing a changed skill tool
  call, ask the owner about a live case on both providers. Never launch paid runs without approval.
