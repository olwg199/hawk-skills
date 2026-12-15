# Review and fix evals

Run the installed skills against temporary Git repositories with [the eval runner](../evals/run.py).
Live runs use the selected provider’s login, settings and plan limits. Start them only on request.

## Run named cases

Install the skills, sign in to the selected CLI and run from the project root with Python 3 and Git. No shell is
needed; on Windows, call `python` instead of `python3`.

```sh
python3 evals/run.py --provider codex quick-review-chat quick-review-chat-all
python3 evals/run.py --provider claude quick-review-clean-diff
```

Claude is the default. The selected CLI also judges written answers; Claude judges with Sonnet and no tools or
MCP servers. It still loads the user's `CLAUDE.md`, so the verdict is read from the answer's first word. Codex uses
the CLI on PATH or the
bundled CLI in ChatGPT.app on macOS. Claude uses `claude -p` and the case’s allowed tools. Codex uses
ephemeral sessions, read-only for reviews and judges and workspace-write for cases allowing Edit or Write.
These sandbox modes do not reproduce Claude’s individual tool permissions.

Each folder under [evals](../evals/) supplies a scaffold, prompt, case settings and graders. List each case
once. The runner rejects duplicate names regardless of capitalization before starting any runs.
Each repetition uses a fresh fixture.
Use `--keep` to retain it. The chat pair attributes one edit in the prompt and
leaves another session’s edit in the same hunk. The default should flag only the first bug. The explicit
`all` case should flag both. This tests supplied chat context in one turn.

## Read the results

Open the printed directory under `evals/results/` for final reports, Claude transcripts or Codex tool summaries,
and `summary.json` with a reason for each result. Git ignores this directory. Each run in `summary.json` also has a
`usage` block: cost, time, requests, input tokens for the main agent and its helpers, and the helpers launched.
Codex reports tokens but no cost or time.

- **Behavior** covers findings and repository outcomes, including file assertions and commands.
- **Reporting** covers required details, locations and status lines. Equivalent wording must retain the facts.
- **Execution** covers tool use and side effects. Codex counts successful skill reads showing the skill name
  with or without line numbers, agent launches and shell commands that ran. Declined commands do not count.
  Codex lacks equivalent Read and Grep events and can omit delegated commands.
  A check that needs unavailable evidence is unsupported.

Exit 0 means every check passed. Exit 1 means at least one failed, including an unfinished run.
Exit 2 with an unsupported summary means incomplete coverage. Invalid arguments also exit 2.
A failed reporting check still fails the run even when the code works.

For Codex quick reviews, `reviewer-count` compares the number on the Reviewers line with distinct
subagent IDs from completed launches. The summary distinguishes events from agents. A missing ID
makes this check unsupported. The count does not verify model or effort.

## Maintain cases

Each case builds its repository in `scaffold.py`: a `build(repo)` function that uses `Repository` from
[the fixture builder](../evals/fixture.py). Its `scaffold.sh` only hands over to `scaffold.py`, so
`claude plugin eval`, which runs scaffolds as Bash, builds the same repository.

The `runs` and `timeout_seconds` settings in `case.yaml` control repetition and task timeout. Graders use
`command`, `file` or `llm` for behavior, `regex` for reporting and `tool_used` and `budget` for execution by default.
Set `category` in a grader when its purpose differs. Categories do not affect pass criteria.

A `command` grader runs one program without a shell, so `&&`, pipes and redirects are rejected; `python3` runs
the runner's own Python. A `budget` grader sets `max_cost_usd`, `max_input_tokens` or both, and fails a run that
goes over; a provider that does not report the value makes it unsupported.

Run the runner tests offline with `python3 -m unittest discover -s tests -p test_eval_runner.py`.
