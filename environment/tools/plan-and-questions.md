# Plans and structured questions (rules 14 and 21)

Read before writing a plan or asking a structured choice question.

## Plan shape (rule 14)

Use the hawk-build plan shape in plain words (no shorthand), scaled to the task (a small change is one work item):

- **Outcome:** the observable result.
- **Needed:** what the user asked for and their constraints.
- **Decided:** choices already made, each citing the decision-log row and the question it answers.
- **Work items (`W1`, `W2`, …):** each with `Why`, `Work`, `Paths`, `Verification` and one status:
  `needs details`, `needs decision`, `waiting approval`, `approved`, `in progress`, `done`, `excluded`.
- **Boundaries:** out of scope, what must not change.
- **Acceptance checks:** what the user will see when it is done.

Open decisions in a plan are asked in the question shape below.

## Structured questions (rule 21)

Ask when the user opens a discussion ("let's discuss", ends with a question) or work is truly blocked on a decision
only the user can make.

- **Blocks before asking** (localized to the user's language; in Russian: Вопрос / Варианты / Плюс / Минус / Цена /
  Рекомендация / Применить):
  - **Question:** what is decided and why now, one or two lines.
  - **Options:** one block each — what it is (one sentence for an unfamiliar model, tool or library), then
    Good / Bad / Cost (time, size, risk, what changes).
  - **Recommendation:** which and why, one line.
- **Choice tool:** 2–4 options, recommended first, multi-select unless options exclude each other (then say so). Keep a
  free-form answer open.
- **Multiple independent items:** every item the user can accept on its own stays pickable on its own; an "all" option
  never replaces that. With two or more items, first ask: all, one by one, or none; after "one by one", ask one option
  per item, grouped by topic, up to 4 items per question, then further rounds. A single item gets two options: do it, or
  leave it as is.
- **No choice tool or no multi-select:** keep the blocks, then ask in chat, numbered when there are several questions;
  for a list of items, ask which to take (all, none or their numbers).
- **When blocks do not fit** (a missing fact or plain yes/no with no options to compare): ask one short line in chat;
  no choice tool needed.
- **Closing a discussion:** once settled, the last question offers `"Apply: …"` options (rule 10) in the user's
  language.
