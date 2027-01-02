---
name: hawk-environment-setup
description: >-
  Set up or update the owner's personal agent environment (global Claude, Codex and Antigravity rules, the
  no-AI-in-commits, PR and secret hooks, agent hook settings, git hooks) and an existing HawkBrowser installation
  on this computer. Use only when the user asks to set up, sync, update, check or repair their environment or
  global rules, or invokes `$hawk-environment-setup` or `/hawk-environment-setup`. Do not use for updating the skill set
  (that is hawk-skills-update) or for project-level rules (that is hawk-project-rules-review).
---

# Hawk Environment Setup

Invocation text: $ARGUMENTS

If the invocation text is empty or a literal placeholder, use the entire user request.
Strip the skill name only when it starts the request as a command.
For `check` or a request to inspect without changes, run only steps 1 and 3 and report.
Update and apply only for a bare skill command or a request to set up, update or repair the environment.

For HawkBrowser, use the current branch's HEAD by default. Only on an explicit request to use the working tree
(`--browser-local` or equivalent wording), skip the pull and pass `--browser-local` on macOS/Linux or
`-BrowserLocal` on Windows to every check and apply, before the replacement options.

The hawk-skills repository keeps the owner's environment in `environment/`. `environment/install.ps1` (Windows) and
`environment/install.sh` (macOS, Linux) call `environment/environment.py`, which does all the work: it copies the rule
files, subagent roles and hooks, merges `~/.claude/settings.json`, `~/.codex/hooks.json` and `~/.gemini/config/hooks.json` and sets git settings. This skill
runs it and reports; it never edits home files by hand. The hawk-skills installer copies skills and never
applies the environment, so other users of these skills are not affected unless they run this skill.

## Steps

1. **Find the repository.** Read `~/.hawk-skills-repo` (saved by the hawk-skills installer). If it is missing, ask the user
   where hawk-skills is cloned.
2. **Update.** Skip this step for `--browser-local`. Pull only on `main` (`git branch --show-current`) with an empty `git status --short -- environment`:
   `git pull --ff-only`. On another branch, with uncommitted changes there, or when the pull cannot fast-forward, do not
   pull, switch, merge or rebase: say so and continue with the files as they are. Do not run the hawk-skills installer here.
3. **Check.** Run the environment installer with `check` (`environment/install.ps1 -Mode check` or
   `environment/install.sh check`). Each output line says what its status means. Every line other than `ok` is an item:
   `CHANGED` waits for step 4, and `PRIVATE` blocks any commit (see Rules).
4. **Decide on `CHANGED` items.** For each one, show the user what it holds that the repository version does not (for a
   rule file, the rules missing from the repository version; for a hook, what it does), then follow
   [Questions](references/report-format.md#questions) in the all / one by one / none layout:
   - **Replace all** (recommended), **one by one** (then one "Replace: <item>" option per item, multi-select), or
     **Keep all for now**. With one item: "Replace: <item>" or "Keep it for now".
   - A replaced item is moved to the backups, the repository version is installed, and step 8 offers back whatever is
     worth keeping.
   - A kept item is not replaced; plain apply still updates every other item, and `check` keeps reporting it.
   Never replace a home item without this confirmation.
   Treat HawkBrowser as one item. Compare the listed files with the selected source. Keep the installation intact
   if the user declines.
5. **Local rules and tool instructions for this computer.** Each home rule file is the shared rules, then the agent's
   rules, then this computer's own rules from `~/.hawk-environment/local/common.md` (shared across all agents here) and
   `claude.md`, `codex.md`, `antigravity.md` (installed apps, MCP servers, rules that always apply here). Instructions needed only before using one tool (its
   paths, devices, how to run it) go to `~/.hawk-environment/local/tools/<name>.md`, one file for all agents, and
   `~/.hawk-environment/local/common.md` (or an agent's own local file for one-agent tools) lists it under "Tools on
   this computer (rule 27)": when to read it, `{tools}/<name>.md`, and any prohibition that must always apply. apply copies these files and `environment/tools/` into every agent's tools folder
   and fills in `{tools}`. None of this goes into git. When `check` notes a local rules file as missing, or the user
   asks to refresh it:
   - **Research:** look at this computer for what the rules should say: MCP servers registered in `~/.claude.json`,
     `~/.codex/config.toml` and `~/.gemini/config/mcp_config.json`, local AI tool folders and their README (ComfyUI,
     model folders), and anything the other computer's rules mentioned that the user names.
   - **Propose and ask:** write the proposed local rules in the chat, then ask in the question shape of the report format
     (what was found, what each rule would say), in its all / one by one / none layout with one "Apply: …" option per
     proposed rule. Never guess a path you did not see.
   - **Write** the confirmed text to the local file.
6. **Compare local rules with the global ones.** On every run except `check`, read the shared rules
   (`environment/rules.md`, with the files in `environment/tools/` that it points to) and the agent's rules
   (`environment/<agent>/rules.md`), then judge every rule in
   `~/.hawk-environment/local/common.md`, `claude.md`, `codex.md`, `antigravity.md` and `tools/` as
   [rules comparison](references/rules-comparison.md) describes; a long instruction for one tool inside a local rules
   file is Belongs elsewhere (its own file in `tools/`).
   Local rules hold only what is specific to this computer, so Belongs elsewhere here means a general working rule that
   could go into the shared rules (a suggestion, never written there by this step).
   - When every rule is Keep, say so in one line and go on.
   - Otherwise write the findings and ask about the planned removals and moves in the all / one by one / none layout,
     one option per change ("Apply: remove <rule>", "Apply: move <rule> to <file>"). Each Contradiction gets its own
     single-choice question: "Apply: remove the local rule" or "Apply: mark it as a deliberate override because
     <reason>".
   - For what the user picked: replace `~/.hawk-environment/local.bak/` with a copy of `~/.hawk-environment/local/`
     (remove the old copy if it exists: `Remove-Item -Recurse -Force` or `rm -rf`; then `Copy-Item -Recurse` or
     `cp -R`), then edit the local files.
   - Check every removed rule against the shared and agent rules read above, name the rule that covers it, and put back
     any that nothing covers.
7. **Apply.** If HawkBrowser is outdated or approved for replacement, have the owner finish active browser sessions,
   use Stop all and close browser MCP clients as described in `tools/browser/AGENT_INSTALL.md`.
   Run the environment installer in `apply` mode. For the items the user chose to replace, add
   `-Replace` followed by exactly those items as `check` printed them (`install.ps1 -Replace ~/.claude/CLAUDE.md
   core.hooksPath`, or `install.sh apply --replace ...`); never `-Replace` alone unless the user chose to replace every
   `CHANGED` item. Note every `backed up` line and the `old file backed up` paths of `settings.json` and `hooks.json`.
   Then run `check` again: no `missing`, `outdated`, `SETTINGS`, `UNKNOWN`, `CLASH`, `MISSING` or `PRIVATE` line may remain, and `CHANGED`
   only for items the user chose to keep.
8. **Add back what is worth keeping.** Go through every backup from step 7:
   - **HawkBrowser:** report the backup of the modified files. Leave Chrome registration and client settings alone.
   - **Rule files:** list the rules the installed version does not already cover (skip duplicates and rules the
     repository rules contradict; name any contradiction). For each one propose where it goes: shared
     (`environment/rules.md`, or `environment/<agent>/rules.md` when only one agent needs it) or this computer only
     (`~/.hawk-environment/local/common.md` when shared across agents here, or `~/.hawk-environment/local/<agent>.md`
     for one agent; always for paths, tool folders, installed apps and anything personal).
     An instruction needed only before using one tool goes to `environment/tools/<name>.md` (shared) or
     `~/.hawk-environment/local/tools/<name>.md`, listed as step 5 says.
   - **Hooks:** a replaced git hook, or a hooks folder link (its target folder is left as it was): say what it did and
     offer it back (into `environment/git-hooks/` if shared).
   - **Settings:** compare the `settings.json` and `hooks.json` backups with the new files and list every value that
     changed or disappeared. Offer each back except `includeCoAuthoredBy`, `attribution`, `hawk-no-ai-in-pr`,
     `hawk-no-secret-output` and the Codex hook commands managed by `merge_codex_hooks` in `environment.py`.
   - **Git settings:** a replaced `core.hooksPath` or `core.autocrlf` is saved in `~/.hawk-environment-state.json`; name
     it.
   Ask in the question shape of the report format, in its all / one by one / none layout with one "Apply: …" option per
   item to add back (naming where it goes), write only what the user picks, then apply and `check` again.
9. **Before proposing a commit** of changes under `environment/`, run `python -m unittest discover -s tests`
   in the repository and read the `environment/` diff for private details (see Rules). Never commit or push without the
   user's approval of that commit.
10. **Report** as [report and question format](references/report-format.md) describes, in the user's language:
   - **Done:** what was installed, replaced, removed or added back, by name, and the backup folder once.
   - **Checked:** the final `check` and the unit tests, each pass or fail.
   - **Open:** items kept as `CHANGED`, a commit or push waiting for approval, and that new sessions pick the rules up
     on their next start. After a HawkBrowser update, remind the owner to reload HawkBrowser in
     `chrome://extensions` and restart the browser MCP clients.
   Do not repeat the step 6 findings.

Ask the questions of steps 4 and 6 in one round: write the findings of each, then put all their questions into one
call of the question tool, adding calls only when one call holds too few questions. When step 5 runs, it asks and
writes first, in its own round, and step 6 then judges the written local files. Step 8 asks after apply, in its own
round.

## Rules

- Role definitions in `environment/claude/agents/` and `environment/codex/agents/` go to `~/.claude/agents/`
  and `~/.codex/agents/` respectively. The installer leaves each host's main model and reasoning under local control.
- For an existing managed `auto_review.policy`, `check` compares the bundled Codex policy plus
  `environment/codex/auto-review.md`. `apply` updates only that value in `~/.codex/config.toml`.
  Report `SETTINGS` if the policy was edited or cannot be synced safely. Even `--replace` leaves it untouched.
- Every home file is a copy, never a link: rule files, the tool folders (`~/.claude/hawk-tools/`,
  `~/.codex/hawk-tools/`, `~/.hawk-environment/hawk-tools/`, outside `~/.gemini/` so Antigravity reads it without hitting its protection boundary),
  `~/.claude/hooks/hawk/`, `~/.codex/hooks/hawk/`, `~/.gemini/config/hooks/hawk/` and `~/.githooks/`. Edit shared files in `environment/` and
  this computer's rules and tool instructions in `~/.hawk-environment/local/`, then apply; an edit made in a home copy shows as `CHANGED`. Other files in `~/.claude/hooks/`, `~/.codex/hooks/` and
  `~/.gemini/config/hooks/`, other hooks in both `hooks.json` files, and the rest of the user's settings are
  never touched.
- **Nothing private in git.** `environment/` is published with hawk-skills: no user names, home folder paths, drive paths,
  hostnames, emails or tokens. `check` finds only this computer's user name, its home folder path and drive paths, reports
  them as `PRIVATE` and exits with an error. Before proposing a commit, also read the `environment/` diff yourself for
  hostnames, emails, tokens and other personal details. Move anything private to the local rules, and never commit or
  push while a `PRIVATE` line or such a detail remains.
- Commit messages are checked by `~/.githooks/commit-msg`, which sees the exact message. PR, issue and release text is
  checked by the PreToolUse hook `no_ai_in_pr.py`, and a command or file read that would print a secret by
  `no_secret_output.py`, in each agent’s `hooks/hawk/` folder. In Claude Code the PostToolUse hook `eol_guard.py`
  also restores the line endings `.gitattributes` asks for in each file an edit tool writes. Each registered entry
  runs its script only when the file exists, so a missing script never blocks other commands.
  Codex runs both hooks on Bash commands after you review and trust them in `/hooks` in the CLI.
- Before step 6 changes the local rules, the whole `~/.hawk-environment/local/` folder is copied to
  `~/.hawk-environment/local.bak/`: one copy, replaced each time step 6 changes the local rules, kept only to compare
  against; name it in the report.
- Replaced files go to `~/.hawk-environment-backups/<time>/`; name that folder once in the report. Never copy credentials or session
  files.
