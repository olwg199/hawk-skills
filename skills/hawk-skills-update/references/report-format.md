<!-- Packaged from docs/report-format.md in hawk-skills. Edit that source and run scripts/sync-agent-instructions.py --write. -->

# Report and question format

Shared by every Hawk skill that reports results or asks the user something. It applies the same way in Claude Code,
Codex and Antigravity. A skill's own output template sets which sections and lines appear; this file sets how they are
written. Where a skill template shows a one-line finding that breaks something, write the full finding block below
instead.

## Language

Write the whole report and every question in the language the user writes in, including headings and option labels.
Keep code identifiers, paths, commands, IDs (`F1`, `P1`, `S1`) and fixed status phrases that other tools or users
search for (`Ready to commit from review perspective.`, `Generated with <skill>`) as they are. A suggested commit
message follows the project's commit language, English when the project has no rule.

## Findings

Every problem or error that breaks something gets a block, each field one line, never a bare count ("4 problems
found"):

- **F1 · P1 · `path/to/file:42` — short title in plain words**
  - **What breaks:** the concrete situation that triggers it and what the user or system would see.
  - **Why it matters:** the impact, and `confirmed` or `inferred`.
  - **Fix:** where and how to repair it and what that costs (size, risk, what else changes).

Use the same block for findings relayed from a sub-agent or another session, after reading its full report. Minor and
optional items (wording, style, simplification leads, improvement opportunities, test ideas) are one line, as
[Length](#length) says.

## Length

- Keep a reply within about 10 lines unless the user asks for detail or the work needs more (several findings, a plan).
- Each item is one line: where, then what was done or found (was → now), for example `` `Button.tsx:12` — padding
  8 → 12``. A minor item is one line too: where, what, and the fix or what it gives.
- Small finished work (one change, one answer): one to three lines, no headings, plus one line on what was not verified
  or waits for approval.
- No reasons, no account of how it was found and no links between items unless the user asks or the item cannot be
  understood without them. Never repeat what the user said or already knows, or what the diff shows.
- Problem blocks, questions and plans keep their own shape.

## After finished work: report, no question

Size the report as [Length](#length) says. Larger work has only the sections that have content:

- **Done:** one line per change, as in [Length](#length).
- **Checked:** each check as what was run and pass or fail (`unit tests pass`), and what was not run. No counts,
  durations, versions or command output; quote output only to explain a failure.
- **Open:** what is not done or not verified, and what waits for the user's approval (commit, push, deploy) as a plain
  statement ("staged, not committed").
- **Suggestions** (optional): possible next steps or options, each with one line on what it gives, written as
  statements.

Do not end finished work with a question, a "shall I fix everything?" prompt or question buttons; the user reads the
report and says what to do next. A host's end-of-turn summary box gets the recap only.

## Unclear requests

Before acting on a user message, read it, the recent chat and the project evidence that bears on it.

- One reasonable reading that is low-risk and changes no scope, behavior, files, output or external state: state the
  assumption and go on.
- Two or more readings that lead to materially different work: ask one targeted question that names them and how they
  differ ("Did you mean A or B?", never "Can you clarify?"), in the shape of [Questions](#questions), with 2–3 choices
  and the evidence-backed reading first.
- Ask only the smallest set of blocking questions, never one the request or context already answers. An unclear request
  never widens the scope or permits a consequential change.

## Questions

Ask only when the user opens a discussion (asks to discuss, or ends the message with a question) or when work is
truly blocked on a decision only the user can make (the skill's clarification and approval gates).
For a missing fact or plain yes/no with no trade-offs, ask one short line directly.

For choices, run `python3 "$HOME/.hawk-tools/format-question.py"` (`python` on Windows) with UTF-8 JSON
in the same invocation. In Codex on POSIX use `--input-json '<JSON>'` and encode apostrophes as `\u0027`.
In Codex on PowerShell set `$OutputEncoding = [System.Text.UTF8Encoding]::new($false)` for the call
and pipe a single-quoted here-string to Python on stdin. Other callers can use stdin. Never include secrets.
Keep values single-line and separate from shell code. Supply `language` (`ru` or `en`),
`question` (decision and why now), `options` (2–4, preferred first), and `recommendation` (why the first).
Each option needs a unique `label`, `description` (explain unfamiliar terms), `good` (benefit),
`bad` (risk) and `cost` (time, size or behavior changed). In Claude Code write it with the file-writing
tool to a file in the session's temporary directory outside the project and pass `--file "<path>"`.
Correct rejected fields and retry.
Show the accepted `report` and use the returned `options` as labels. For an unavailable tool or other
language, write equivalent localized blocks directly. Formatting never asks, approves or executes.
Keep every independently selectable item available in the per-item round.

Then ask through the host's structured question tool when it has one (Claude Code: `AskUserQuestion`; Codex: its
structured user-input tool; Antigravity: `ask_question`), with 2–4 options per question, the recommended ones first, and
room for a free-form answer for the user's comments. Ask with multi-select by default; use single choice only when the options exclude each other,
and say so in the question. With two or more items, first ask one single-choice question: all of them, one by one, or
none. After "one by one", ask multi-select questions with one option per item, grouped by topic (up to 4 items per
question, as many questions as the tool takes in one call, then further rounds). A single item gets two options: do it,
or leave it as is. Without such a tool, or when it has no multi-select, list the items numbered in plain chat after the
blocks and ask once which to take (all, none, or their numbers).

Work starts only from the user's command or from a picked option that names the action and lists what will run
("Apply: …", or a gate option such as "Replace: …", in the user's language). Until then, any other answer or picked
option is a decision: nothing is changed because of it, and only read-only research runs. Once the user has asked for
the work (a direct request or the skill's invocation), an answer to a blocking question lets it go on within that
request; a gate the skill requires still needs its own confirmation, and an answer that goes beyond the request needs an
"Apply: …" option. Offer "Apply: …" options only once the plan they start is written out, in the layout above.
