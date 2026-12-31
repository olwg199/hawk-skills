# hawk-skills

Personal agent skills for Claude Code, Codex and Antigravity: build, docs, review and fix workflows, versioned in one place.

## Skills

| Skill | What it does |
|---|---|
| [hawk-build](docs/skills/hawk-build.md) | Plans and carries out a feature, fix, refactor or investigation. |
| [hawk-docs](docs/skills/hawk-docs.md) | Writes, updates and organizes project docs, agent instructions and record migrations. |
| [hawk-project-rules-review](docs/skills/hawk-project-rules-review.md) | Checks project rules and agent config against your global rules. |
| [hawk-project-review](docs/skills/hawk-project-review.md) | Explains and assesses an existing project area. |
| [hawk-quick-review](docs/skills/hawk-quick-review.md) | Reviews this chat’s uncommitted changes by default. Use `all` or `full` for the whole worktree. |
| [hawk-fix-review-findings](docs/skills/hawk-fix-review-findings.md) | Fixes findings and applies suggested simplifications by default. |
| [hawk-skills-update](docs/skills/hawk-skills-update.md) | Checks for updates or refreshes installed skill copies on request. |
| [hawk-environment-setup](docs/skills/hawk-environment-setup.md) | Applies the owner's personal agent environment (owner only). |

## Using a skill

All three agents can select a skill from its description. For example, ask “Review my uncommitted changes”
to use [hawk-quick-review](docs/skills/hawk-quick-review.md).

To pick a skill yourself, type its name and select it from the menu.

| Agent | Example |
|---|---|
| Claude Code or Antigravity | `/hawk-build` |
| Codex desktop app | `@hawk-build` |
| Codex CLI | `$hawk-build` |

## Install

Requires Git and Python 3.9 or newer; the scripts use only Python's standard library, so no packages are installed.

macOS/Linux:

```bash
git clone https://github.com/olwg199/hawk-skills.git ~/hawk-skills
~/hawk-skills/install.sh
```

Windows (native PowerShell, no Bash or WSL):

```powershell
git clone https://github.com/olwg199/hawk-skills.git "$HOME\hawk-skills"
powershell -ExecutionPolicy Bypass -File "$HOME\hawk-skills\install.ps1"
```

The installer copies skills for each detected agent and links [`tools/`](tools/) at `~/.hawk-tools`.
It leaves personal rules and hooks unchanged.
Reload the agent session after installation. For updates, use [hawk-skills-update](docs/skills/hawk-skills-update.md).

- `--all` / `-All` installs for all three agents before their first launch.
- `--claude-commands` / `-ClaudeCommands` adds command mirrors for older Claude Code versions.

## Tools

Scripts agents run instead of writing one-off code for the same job, at `~/.hawk-tools` after install:

| Tool | What it does |
|---|---|
| [Hawk Browser Extension](tools/browser/README.md) | Local MCP clients use separate Chrome tabs with HTTPS access by default. Blocking a domain blocks its subdomains for every client. [Set up the extension and host](tools/browser/AGENT_INSTALL.md). |
| `text-edit.py replace` | Puts given text in place of text that appears exactly once in a UTF-8 file, keeping its byte-order mark and line endings. |
| `diff-size.py` | Counts the files and changed lines of uncommitted changes, untracked files included, against given limits. |
| [`submit-review.py`](docs/submit-review.md) | Validates Quick Review, Fix, Build and Docs reports and returns a report ID and formatted Markdown. |
| [`format-question.py`](docs/report-format.md#questions) | Validates choices and formats the question for the host's native question tool. |

## More

- [Project documentation](docs/README.md): shared rules the skills follow, and how to maintain them.
- Tests: `python -m unittest discover -s tests`.
- [Run review and fix evals with Claude, Codex or Antigravity](docs/evals.md).
