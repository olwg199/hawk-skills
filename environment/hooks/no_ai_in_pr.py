"""Claude Code and Antigravity PreToolUse hook: block a GitHub PR, issue or release command whose text names an AI helper
or a co-author.

User rule: commits and PRs are the user's own. Commit messages are checked by the git commit-msg hook (~/.githooks), which
sees the exact message. Git never sees PR text, so this hook covers gh. It searches the whole command without parsing the
shell: a rare false block on a gh command is cheaper than a missed one. Keep the word list in step with
~/.githooks/_check_message.sh.
"""
import json
import re
import sys

GH = re.compile(r"\bgh\s+(?:pr|issue|release)\s+(?:create|edit|comment|review|merge)\b")
# File names, file and folder paths with a slash that end in an extension or a slash (environment/claude/rules.md, as
# the commit hook allows) and the PR's branch (Claude Code names worktree branches claude/...) are not text about the
# change.
ALLOWED = re.compile(
    r"(?:CLAUDE|GEMINI)\.md|\.(?:claude|gemini|antigravity)\b|(?:--head|-H)[\s=]+\S+"
    r"|(?<![^\s'\"=])[^\s'\"=:]*/[^\s'\"]*(?:\.[a-z][a-z0-9]{0,7}|/)(?=[\s'\",;:)!?.]|$)",
    re.IGNORECASE,
)
# Whole words only, so "Regenerated", "philanthropic" or "generated with TRELLIS" pass.
FORBIDDEN = re.compile(
    r"co-authored-by|(?<![a-z])(?:claude|anthropic|gemini|antigravity|google deepmind)(?![a-z])"
    r"|(?<![a-z])generated (?:with|by) ai(?![a-z])|ai-generated|\U0001F916",
    re.IGNORECASE,
)


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except Exception:
        return 0
    if not isinstance(data, dict):
        return 0
    is_antigravity = "toolCall" in data or "hookEventName" in data
    if is_antigravity:
        args = (data.get("toolCall") or {}).get("args") or {}
        command = str(args.get("CommandLine") or "")
    else:
        command = str((data.get("tool_input") or {}).get("command") or "")
    found = FORBIDDEN.search(ALLOWED.sub("", command)) if GH.search(command) else None
    if not found:
        if is_antigravity:
            print(json.dumps({"decision": "allow"}))
        return 0
    reason = (f"BLOCKED: this GitHub text contains '{found.group(0)}'. PRs, issues and releases are the user's own: "
              "no co-author, no mention of Claude, Gemini, Antigravity, Anthropic, Google DeepMind or AI. "
              "Rewrite it and run it again.")
    if is_antigravity:
        print(json.dumps({"decision": "deny", "reason": reason}))
        return 0
    sys.stderr.write(reason + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
