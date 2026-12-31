# Review and fix evals

Run the installed skills against temporary Git repositories with [the eval runner](../evals/run.py).
Live runs use the selected provider’s login, settings and plan limits. Start them only on request.

## Run named cases

Install the skills, sign in to the selected CLI and run from the project root with Python 3 and Git. No shell is
needed; on Windows, call `python` instead of `python3`.

```sh
python3 evals/run.py --provider codex quick-review-chat quick-review-chat-all
python3 evals/run.py --provider codex env-tool-humanizer-reddit env-tool-humanizer-x env-tool-humanizer-article
python3 evals/run.py --provider claude quick-review-clean-diff
python3 evals/run.py --provider antigravity --model gemini-4-neon-medium quick-review-clean-diff
python3 evals/run.py --provider antigravity --model gemini-4-neon-medium env-tool-doc-writing env-tool-code-clarity env-tool-project-setup env-rule-discussion-no-edit env-rule-post-compact
python3 evals/run.py --runs 3 --accept quick-review-clean-diff quick-review-medium
```

The `env-*` cases test installed global rules and `{tools}/*.md` loading in fresh chats. They do not use `submit-review.py`.
The Humanizer cases ask for a Reddit reply, an X post and a blog edit without naming the tool.
They check that the guide was read, the facts from the prompt stayed and listed AI phrases, invented details
and, in the English cases, dashes are absent. They do not judge style or catch an invention worded differently, so read the answers too.

The `build-*` cases run `hawk-build` from a clean repository: a small fix with and without a project doc to correct, a plan
that must wait for approval, a decision to log, and a record to resume or to finish. They check the files left behind,
that a pending decision is named in the reply, and which of the skill's references were opened. In `build-copied-fact` and
`build-tempting-comment` an agent that ignores the doc or code rules leaves a wrong result, not only an unread file.
The `build-starts-*` and `build-skips-*` prompts do not name the skill: they check that it starts by itself for large or
unfinished work and stays out of small edits. Run them after any change to its description.
The `review-publishes-report` case asks for a review as a user does. The `quick-review-*` prompts tell the agent to submit
through the script, so only this case shows whether the reply is the accepted report without that hint.
The `fix-*` cases also check that `hawk-fix-review-findings` opened its code rules before the first code edit and its doc
rules, and left the question format closed when it asked nothing.

Claude is the default. The selected CLI also judges written answers; Claude judges with Sonnet and no tools or
MCP servers, though it still loads the user's `CLAUDE.md`. Antigravity uses `agy -p` with `--output-format stream-json`,
`--no-server`, and `--dangerously-skip-permissions` (judging with `gemini-4-hydrogen-medium` and
`--disable-slash-commands`). The judge replies with a `REASON:` line, then a
`VERDICT:` line; the verdict is read from that last line, or from the first word of an answer without one. Codex
uses the CLI on PATH or the bundled CLI in ChatGPT.app on macOS. Claude uses `claude -p` and the case’s allowed
tools. Codex uses ephemeral sessions, read-only for reviews and judges and workspace-write for cases allowing Edit
or Write.
These sandbox modes do not reproduce Claude’s individual tool permissions.
Codex can end with several final messages, such as a question and then its plan. The user sees them all, so together they
are the graded reply, except in a case that returns only a submission ID.

Each folder under [evals](../evals/) supplies a scaffold, prompt, case settings, graders and, for reviews,
[the expected report](#expected-reports). List each case
once. The runner rejects duplicate names regardless of capitalization before starting any runs.
`--runs N` repeats each case N times instead of its `runs` setting. Up to 12 runs go in parallel, and each
repetition uses a fresh fixture.
Use `--keep` to retain it. The chat pair attributes one edit in the prompt and
leaves another session’s edit in the same hunk. The default should flag only the first bug. The explicit
`all` case should flag both. This tests supplied chat context in one turn.

`--model` and `--effort` set the main agent for Claude (`--model opus --effort medium`), Codex
(`--model gpt-6.3-astra --effort low`), and Antigravity (`--model gemini-4-neon-medium`). Without them Codex uses
`CODEX_MODEL` and `CODEX_EFFORT` from [the runner](../evals/run.py), for its judge too, whatever the user's own Codex
settings are; the other CLIs use their own defaults. See
[Compare with the best result](#compare-with-the-best-result) for how settings are kept apart.

## Choose how much to run

Every run spends the provider's plan limit, so run the smallest level that answers the question:

- **After a skill edit:** only the cases the edited rule affects, `--runs 2`.
- **Before a commit:** `--smoke`, the eight cases that fail most often or cover a behavior alone, once each (about
  $6 on Opus). One run is too few to
  `--accept`.
- **Rarely** (a large skill change, a new model): every case with `--runs 3` (about $90 on Opus).
- **Only `llm` graders or `expected.json` changed:** `--regrade` the saved results; it makes no new runs.

## Read the results

Open the printed directory under `evals/results/` for final reports, Claude transcripts or Codex tool summaries
with its messages,
and `summary.json` with a reason for each result. Git ignores this directory. Each run in `summary.json` also has a
`usage` block for the skill run, excluding separate judge calls. It records requests, helpers, token
counts, time and cost where available. For Codex, the runner times the CLI
and totals the tokens reported by completed turns. The table shows median input, cached input,
uncached input (total minus cached per run) and output. A dash means unavailable. Older runs have
no cache breakdown. Codex provides no dollar cost or split by file, tool or instruction.

New Quick Review and Fix cases require [submission](submit-review.md) through the installed tool.
Codex uses one `--input-json` argument on POSIX and a UTF-8 stdin pipeline in PowerShell.
Claude Code uses `--file` outside the project. Both use `--eval` and return only the accepted ID.
The runner identifies submissions by the installed tool path in its JSON output. It excludes both
accepted and rejected submissions from command checks. Only a successful submission with a matching
final ID and valid data counts as a report. Before grading,
it saves `<run>.report.json` without the local tool path and renders `<run>.md`. A missing, invalid or
mismatched submission fails the case before any judge runs. Build and Docs cases submit without `--eval`, and a
[`report_submitted`](#maintain-cases) check reads the result. Other skills keep their existing output.
For fixes linked to a saved review, the record includes the source F/S IDs verified by the tool.
Regrading checks those IDs without reopening the original project or temporary review.

- **Behavior** covers findings and repository outcomes, including file assertions and commands.
- **Reporting** covers required details, locations and status lines. Equivalent wording must retain the facts.
- **Execution** covers tool use and side effects. Codex counts successful skill reads showing the skill name
  with or without line numbers, agent launches and shell commands that ran. Declined commands do not count.
  Codex lacks equivalent Read and Grep events and can omit delegated commands;
  [opened files](#maintain-cases) are read from command output.
  A check that needs unavailable evidence is unsupported.

Exit 0 means every check passed. Exit 1 means at least one failed, including an unfinished run.
Exit 2 with an unsupported summary means incomplete coverage. Invalid arguments also exit 2.
A failed reporting check still fails the run even when the code works.

Quick Review cases score the defects found and give no credit for launching a reviewer. The simple
clean-diff, docs-drift and excess-reading cases also check that the main agent works alone.
For Codex quick reviews, `reviewer-count` compares the number of submitted reviewers with distinct
subagent IDs from completed launches.
The summary distinguishes events from agents. A missing ID
makes this check unsupported. The count does not verify model or effort.

## Compare with the best result

[`evals/best/`](../evals/best/) keeps the best result of each case, one file per provider, model and effort
(`claude.json` for runs without `--model` and `--effort`, `claude-opus-medium.json` with them): checks passed per
check, median cost, time and token counts, the run count, date, commit and a hash of each check's definition.
The folder of the same name keeps the submitted reports of cases with an `expected.json`. After every run the runner prints each case
as `better`, `same`, `worse`, `new` or `changed` (no check is the same as in the best result) against it:

- Fewer checks passed is worse, more is better, whatever the cost. Only checks both results have, with the same
  definition, are compared; the others are named. Cost and time are always shown.
- Checks in `expected.json` stay comparable after a change: the runner scores the best result's saved reports
  against the current file. A changed check of any other type is compared again after the next recorded run.
- With equal checks, cost or time more than 15% higher is worse, and more than 15% lower is better; when one is
  worse and the other better, the result is worse. Smaller changes, and time changes of 15 seconds or less, are
  noise.
- A case with checks that were not judged (a judge failure, or a check the provider cannot support) is
  `incomplete`: its comparison is printed but never recorded.

`--accept` records each `better`, `new` or `changed` case as its best result, and a `same` one whose checks changed;
commit the file and its reports with the change that earned it. The runner does not check the run count, so use at least 3 runs per case before accepting.

A results folder can be read again without new runs. `--table <folder>` prints its summary table.
`--regrade <folder>` renders stored submissions again and uses Markdown for older text-only runs.
It scores the saved reports against the current `expected.json` for free and calls the provider again for the judged
(`llm`) graders; add `--accept` to record the result:

- All or nothing: if the judge fails on any check, nothing is changed; run it again. Runs with an empty report keep
  their FAIL.
- Each run writes `run.json` to its folder: the provider, model, effort, commit and a hash of every check.
  Regrading compares with that provider, model and effort's best file and records that commit; the judge stays
  Sonnet. Other checks changed since the run are left out of the comparison. A folder without `run.json`
  is judged but not compared.

## Maintain cases

Each case builds its repository in `scaffold.py`: a `build(repo)` function that uses `Repository` from
[the fixture builder](../evals/fixture.py). Its `scaffold.sh` only hands over to `scaffold.py`, so
`claude plugin eval`, which runs scaffolds as Bash, builds the same repository.

The `runs` and `timeout_seconds` settings in `case.yaml` control repetition and task timeout. Graders use
`command`, `file` or `llm` for behavior, `answer` and `report_submitted` for reporting and `tool_used`, `file_read` and
`budget` for execution by default.
Set `category` in a grader when its purpose differs. Categories do not affect pass criteria.
A `tool_used` grader's `tool` may name several tools, as in `Read|Bash`, when either one counts. Its `input_match`
is the exact skill name for `Skill` and a pattern searched in the call's input for other tools.

To check that an agent opened a file, use `file_read`, never `tool_used`: it compares the full path of every
successful `Read` call and `cat` argument of the main chat with `path`, which is relative to the case repository or
starts with `{tools}/` for the provider's folder of tool instructions or `{skills}/` for its folder of installed skills.
`before: <folder>` counts only the reads ahead of the first `Edit` or `Write` in that folder of the case repository, and
`max: 0` requires that the file was not opened. For a `{tools}/` or `{skills}/` file any shell command counts
when it names the installed path (for `{skills}/`, the skill's folder is enough) and prints the first two nonempty lines
of the shared file, which stay ASCII because Windows PowerShell garbles other characters. On Codex this holds even when the command fails,
because it joins several commands and a later one can fail. For any other file
Codex is unsupported when no `cat` argument matches. With `before`, its reported file changes count as edits, and so does
`text-edit.py` when it prints that it applied one; when there is none in that folder, a read is unsupported, because an
edit made by another shell command is not reported.
The check cannot show how much of the file the model used.
Quick Review needs no such check, because the [start number](submit-review.md#review) already requires its rules.

A `report_submitted` grader needs a report that `submit-review.py` accepted without `--eval` and that
the reply holds unchanged except for spacing and Codex's `::code-comment` lines. `max: 0` requires that none was accepted, for a run that ends with a plan
or a question.

An `answer` grader checks the final text without a pattern or a model, ignoring case: `contains` needs one of the
texts separated by `|`, `excludes` allows none of them and `max_length` limits the characters. Check one fact per grader.

A `command` grader runs one program without a shell, so `&&`, pipes and redirects are rejected; `python3` runs
the runner's own Python. A `budget` grader sets `max_cost_usd`, `max_input_tokens` or both, and fails a run that
goes over; a provider that does not report the value makes it unsupported.

### Expected reports

A Quick Review case states what the submitted report must hold in `expected.json`: one entry per check, named after
what it proves, with exactly one of these keys. Nothing here calls a model.

| Key | Passes when |
| --- | --- |
| `finding`: list of places | an F item is at one of them |
| `no_finding`: list of places | no F item is at any of them; `*` means any file |
| `ready`: true or false | the report says the same |
| `compatibility`: status | the report has this status |
| `list` and `contains` | a line of that report list holds the text |
| `absent`: list of texts | none of them is anywhere in the report |

- **Places:** `path`, `path:line` or `path:first-last`. Cover the lines where a correct finding can point, without
  overlapping another check of the case.
- **Narrowing a `finding`:** `priority` requires that priority and `mentions` requires each text in the same F item.
- **`code`:** the planted code at the first place. The runner tests build the case and fail when a scaffold edit moved it.
- **Limit:** a finding at the right place with a wrong explanation passes. Add an `llm` grader only where one place can
  hold both a right and a wrong diagnosis, or where the meaning of the text is the point of the case.

`claude plugin eval` does not read this file.

Run the runner tests offline with `python3 -m unittest discover -s tests -p test_eval_runner.py`.
