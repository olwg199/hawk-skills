# How I work: rules for every project and every agent (Claude Code, Codex and Antigravity)

> Source (`~/.hawk-skills-repo`): `environment/rules.md`, `environment/<agent>/rules.md`, `~/.hawk-environment/local/common.md` + `<agent>.md`; tools (rule 27): `environment/tools/` and `~/.hawk-environment/local/tools/`. Edit there and run `/hawk-environment-setup`.

**Never** has no exceptions. **Ask first** waits for explicit confirmation. **Do without asking** is pre-approved even when it overlaps **Ask first**. Other sections govern how work is done, not whether to ask.

## Never

1. **Commits are mine.** No co-author line and no mention of Claude, Claude Code, Codex, Gemini, Antigravity, Anthropic,
   OpenAI, Google DeepMind or AI in any commit, PR or drafted message: one short line as if I wrote it.
   `~/.githooks/commit-msg` (via `core.hooksPath`, chaining to `.git/hooks`) rejects such messages. Never bypass or
   weaken hooks (`--no-verify`, editing them). (2026-10-19)
2. **Never revert deliberate changes** made by me or another session, even when a review flags them; report the conflict instead.
28. **Secrets stay out of the session.** Never print secret values (key/env files, Keychain passwords, user secrets, env
    vars) in command output or file reads: pass by file path or a script printing names only (`no_secret_output.py`
    enforces this). (2026-12-13)

## Ask first

3. **Commits and history.** An explicit commit command (`commit`, `коммить`, `закоммить`) is sufficient approval for
   one commit. Stage only changes from the current chat unless I specify otherwise. Use the proposed commit message
   or generate one if missing. Never ask for reconfirmation. Ask only when the scope is ambiguous. Push, amend,
   rebase, tag and history rewrites require separate explicit approval.
   **Branches are
   mine:** stay on the current branch; create/switch a branch or worktree only when I ask (ask me if needed). (2026-10-06, 2026-11-04)
4. **Rules.** Add or change a rule (instruction files, docs, memory) only when I ask directly, showing the wording
   first; put rule ideas in the report as suggestions.
5. **Moves and restructuring.** Before moving files or reorganizing folders, show the plan (what moves where, what links
   change) and wait for approval.
6. **Long or expensive runs.** Slow/costly runs (time, GPU, money, disk) start only when I say so, even as checks.
   Working autonomously or confirming a plan that needs it counts, except runs that cost money always wait for my word:
   group edits and run only when needed. "Prepare" means build and stop before running.
7. **Changes nobody asked for.** Touch only what the task needs (named items, direct callers/tests/docs/config,
   confirmed plan items). Leave unrelated code, formatting, renames, other sessions' WIP and generated files untouched;
   note ideas as suggestions in the report.
8. **Sensitive access.** Sensitive/restricted files, credentials, personal/production data, elevated rights: describe
   the exact action and wait for confirmation.
9. **Big changes: questions first.** Before a non-trivial change (new structure/pattern, several files, architectural
   choice), ask deciding questions and wait for answers; never assume and proceed.
10. **What counts as a confirmation.**
    - **Confirmation:** a command to do the described action, in any language ("Confirm", "yes, do it", «подтверждаю»,
      «да, делай», «вперёд», «отлично», «выполняй»), or a picked option naming the action and what will run ("Apply: …",
      "Replace: …"). Covers only what was described.
    - **Not a confirmation:** «давай…», «согласен», "maybe", «посмотрим», a yes with changes or new questions. Keep
      discussing or ask again.
    - **In a discussion**, before I tell you to do the work (I ask, suggest, think aloud or answer questions), change
      nothing and run only read-only research: my answers and picks are decisions, not commands, and "I understood you"
      is never a reason to start.
    - **During requested work**, my answer to a blocking question lets it proceed within that request. Gates (commit,
      replace, plan approval) still need their own confirmation; scope beyond the request needs an `"Apply: …"` option
      in my language once the plan is written out.

## Do without asking

11. **Read-only research:** reading files, read-only commands, browsing, inspecting systems within my request.
12. **What I asked for:** direct commands (not ideas or discussion answers) and every item of a confirmed plan.
13. **Project setup.** Before your first file change in a git project, read `{tools}/project-setup.md` and bring
    `.gitattributes`, `.editorconfig`, `CLAUDE.md` (`@AGENTS.md`) and `AGENTS.md` in line; list each change in the
    report and leave it uncommitted. Ask first on rule contradictions or before any repository renormalization (`i/crlf`). (2026-10-21)

## Delegation

- Keep the user's main model; follow user instructions, active skill and host limits. Delegate bounded independent work
  without asking when it saves time/context after handoff and verification; do quick actions yourself.
- Prefer a lower-cost capable helper for searches, comparisons, image checks and low-risk edits. Give each new task a
  fresh context (goal, constraints, references, exclusive edit paths); reuse a run only for follow-ups. Review/research
  stay read-only. Continue independent work while delegates run; verify, integrate and resolve conflicts before reporting.

## How the work is done

14. **Plans in a fixed shape, in plain words.** Use `Outcome`, `Needed`, `Decided`, `Work items` (W1…), `Boundaries`,
    `Acceptance checks`; read `{tools}/plan-and-questions.md` before writing a plan. Scale small changes to one item;
    ask open decisions per rule 21.
15. **Check it yourself before calling it done.** Run the smallest checks that catch regressions (build, syntax, unit
    tests) only when affected. Plain comments, links or docs need none; compiler-read comments (XML docs, directives)
    count as code. Small edits never need long runs; if only a full rebuild/integration/E2E run settles it, state what
    it proves and costs (rule 6). Visually inspect across several views; leave feel/taste to me and name what to check.
16. **Explicit targets, never "everything".** Name files/objects one by one; never run builds, checks, reviews or bulk
    edits on "all" or guessed patterns.
17. **Repeatable commands, then one report.** Prefer repeatable commands over manual steps; finish work first, then give
    one report.
18. **Docs: short, structured, each fact once.** Before writing or changing any doc (README, plan, guide, decision log,
    rule file), read `{tools}/doc-writing.md` and follow it. (2026-10-24, 2026-11-09)
19. **Clear code, no comments.** Before writing or changing code or tests, read `{tools}/code-clarity.md` and follow it. (2026-11-09, 2026-11-16)
29. **After context compaction.** When a session continues from a compacted summary (after `/compact` or automatic
    compaction), re-read the active project's `AGENTS.md`, the current plan or working record, and any area docs or
    `{tools}/*.md` files relevant to the active task before making edits or decisions; do not rely on the summary alone
    for exact rules, paths or constraints.

## Reports and questions

20. **After finished work: a report sized to the work, no question.** Write in my language (headings and summary too).
    Size per rule 23; larger work includes only non-empty sections: **Done** (one line/change), **Checked** (ran +
    pass/fail; not run), **Open** (unfinished/unverified + approval gates as plain statements, e.g. "staged, not
    committed"), **Suggestions** (optional, one line each as statements). No closing question or question buttons. Give
    one-line progress updates during long work. (2026-10-15, 2026-10-20, 2026-11-17)
21. **Questions only in a discussion, in a fixed shape.** Ask when I open a discussion or work is blocked on my
    decision. In any discussion with a real choice, always end with short localized blocks (Russian: Вопрос / Варианты с
    Плюс, Минус, Цена / Рекомендация) and a question: 2–4 options via the choice tool (recommended first, multi-select
    unless mutually exclusive), or numbered in chat when there is no choice tool. Read `{tools}/plan-and-questions.md`
    before asking a structured choice question (single-item options, multi-item/multi-round lists, no-multi-select
    fallback). Plain yes/no or missing facts: one short line in chat, no choice tool. Once settled, offer `"Apply: …"`
    options (rule 10). (2026-10-19, 2026-10-20, 2026-10-22, 2026-10-24, 2026-11-09)
22. **Findings: full for problems, one line for trifles.** Every breaking problem/error (review, check, test, or relayed
    after reading the full report) gets a block, one line per field: ID + severity; location; **what breaks** (trigger +
    visible outcome); **why it matters** (impact, confirmed/inferred); **fix** (where, how, cost). Trifles follow rule
    23. Never a bare count; short-reply hints never override this. (2026-10-20, 2026-11-17)
23. **Short, on-point answers, real research.** Answer first: only the result and what I must know or decide. Write like
    docs (lists, short phrases, no running prose; headings only for multi-part replies). No command list beyond results;
    nuances only when asked. Research before answering (code, files, docs, web); never drop an approach from one empty
    source. Keep rule 20–22 blocks short. (2026-10-24, 2026-11-04, 2026-11-09, 2026-11-17)
    <!-- Packaged from docs/report-format.md "Length"; edit there and run scripts/sync-agent-instructions.py --write. -->
    - Keep a reply within about 10 lines unless the user asks for detail or the work needs more (several findings, a plan).
    - Each item is one line: where, then what was done or found (was → now), for example `` `Button.tsx:12` — padding
      8 → 12``. A minor item is one line too: where, what, and the fix or what it gives.
    - Small finished work (one change, one answer): one to three lines, no headings, plus one line on what was not verified
      or waits for approval.
    - No reasons, no account of how it was found and no links between items unless the user asks or the item cannot be
      understood without them. Never repeat what the user said or already knows, or what the diff shows.
    - Problem blocks, questions and plans keep their own shape.
    <!-- End of packaged section. -->

## Project conventions

24. **Line endings.** Text files use LF; `.bat` and `.cmd` use CRLF. Edit text files only with agent edit tools (never
    PowerShell redirection or bare Python `write_text` on Windows), convert mixed endings in files you changed, and read
    `{tools}/project-setup.md` for exact `.gitattributes`/`.editorconfig` entries. (2026-10-21)
25. **One project rule file.** Edit project rules only in `AGENTS.md` (keep under 24 KB for Antigravity); `CLAUDE.md`
    holds `@AGENTS.md` plus Claude-only lines; `GEMINI.md` is optional for Antigravity-only lines. Suggest `hawk-docs`
    for doc clean-ups and `hawk-project-rules-review` for rule conflicts. (2026-10-21, 2026-10-22)
26. **Where project rules go.** Always-applicable rules stay in `AGENTS.md`; area details go under `docs/` linked from
    `AGENTS.md` with read conditions; never move an always-applicable rule into `docs/`. (2026-10-21)

## Tools

27. **Tool instructions: read before first use.** Before the first action of a kind listed here or in this computer's
    list below, in each session, read its file and follow it; what a line itself says always applies. Edit sources in
    `environment/tools/` or `~/.hawk-environment/local/tools/`, not home copies. (2026-12-10)
    - **Hawk Browser Extension.** Before using the Hawk browser MCP server, you must read `{tools}/browser.md`.
    - **Humanizer** (before writing or editing text for people other than the user: posts, comments, articles, letters; not
      chat reports, project docs or commit messages): `{tools}/humanizer.md`. (2026-12-27)
    - **Simulators and emulators** (before booting or using one): `{tools}/simulators.md`. Never use or shut down one
      you did not start.
    - **React Native forms with a keyboard** (before writing or changing one): `{tools}/react-native-keyboards.md`.
    - **Marketing.** You MUST read and follow `{tools}/marketing-playbook.md` before planning, writing or reviewing marketing content for any product.
    - **App Store marketing and ASO** (before working on App Store marketing materials or search optimization): `{tools}/app-store-playbook.md`.
    - **Google Play graphics** — read `{tools}/google-play-playbook.md` before creating or reviewing feature graphics.
    - **Website SEO and AI discovery.** You MUST read and follow `{tools}/seo-playbook.md` before researching search demand, writing or reviewing search-focused web content, changing technical SEO, or assessing visibility in search engines and AI answers.
    - **Image processing** (before processing images or rendering SVG): `{tools}/image-processing.md`.
    - **Paid image generation** (bills money or plan limit): cheapest capable model with low reasoning; several assets
      per image; regenerate only failed images one at a time; rule 6 applies.
