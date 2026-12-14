"""Best-effort check for accidental attribution in GitHub PR, issue and release commands.

Match common patterns in the supplied command text without interpreting shell syntax or reading files.
Keep the word list in step with the commit message check in ~/.githooks/_check_message.sh.
"""
import json
import re
import sys

GH = re.compile(r"\bgh\s+(pr|issue|release)\s+(create|edit|comment|review|merge)\b")
BRANCH = r"""['"]?[\w.][\w./:@+-]*['"]?(?=$|[\s;&|)])"""
PR_BRANCH = re.compile(
    r"\bgh\s+pr\s+(?:edit|comment|review|merge)\s+"
    r"(?:(?:-R|--repo|--add-label|--remove-label)[=\s]+\S+\s+)*" + BRANCH
)
BRANCH_FLAG = re.compile(r"(?<!\S)(?:--head|--base|-H|-B)[=\s]+" + BRANCH)
TEXT_FLAG = re.compile(r"(?<!\S)-[acdrsw]*[bt](?=[A-Za-z])")
ALLOWED = re.compile(
    r"(?:CLAUDE|CODEX|GEMINI)\.md|\.(?:claude|codex|gemini|antigravity)\b"
    r"|(?<![^\s'\"`=])[^\s'\"`=:]*/[^\s'\"`]*(?:\.[a-z][a-z0-9]{0,7}|/)(?=[\s'\"`,;:)!?.]|$)",
    re.IGNORECASE,
)
# Whole words only, so "Regenerated", "philanthropic" or "generated with TRELLIS" pass.
FORBIDDEN = re.compile(
    r"co-authored-by|(?<![a-z])(?:claude|codex|anthropic|openai|gemini|antigravity|google deepmind|ai)(?![a-z])"
    r"|ai-generated|\U0001F916",
    re.IGNORECASE,
)


def forbidden_attribution(command):
    command = re.sub(r"[\\`]\r?\n", "", command).replace("\\`", "`")
    actions = GH.findall(command)
    if not actions:
        return None
    if any(kind == "pr" for kind, _ in actions):
        command = PR_BRANCH.sub(" ", command)
        command = BRANCH_FLAG.sub(" ", command)
    command = TEXT_FLAG.sub(" ", command)
    return FORBIDDEN.search(ALLOWED.sub(" ", command))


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
    found = forbidden_attribution(command)
    if not found:
        if is_antigravity:
            print(json.dumps({"decision": "allow"}))
        return 0
    reason = (f"BLOCKED: this GitHub text contains '{found.group(0)}'. PRs, issues and releases are the user's own: "
              "no co-author, no mention of Claude, Codex, Gemini, Antigravity, Anthropic, OpenAI, Google DeepMind or AI. "
              "Rewrite it and run it again.")
    if is_antigravity:
        print(json.dumps({"decision": "deny", "reason": reason}))
        return 0
    sys.stderr.write(reason + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
