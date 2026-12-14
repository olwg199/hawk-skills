"""Claude Code and Antigravity PreToolUse hook: block a command or file read that would print a secret into the session.

Rule 28 of environment/rules.md: secret values never reach the agent's output. A secret goes to a program by file path or through a script that
prints only names. This hook blocks the usual ways of printing one: listing user secrets or the environment, printing a
key file or a file from ~/Documents/Certificates, printing a Keychain password, and reading such files with the read
tool. It looks for a printing command at the start of each command in the line without parsing the shell: a rare false
block is cheaper than a leaked key. Templates such as .env.example hold no values and stay readable.
"""
import json
import re
import sys

NAME_START = r"(?:^|(?<=[\s/'\"=:(<{,*]))"
KEY_FILE = r"[\w*-]+(?:\.[\w-]+)*\.(?:p8|pem|key|p12|keystore|jks)"
ENV_FILE = r"\.env(?![\w.-]*\.(?:example|sample|template)\b)(?:\.[\w-]+)*"
SECRET_FILE = (r"(?i:" + NAME_START + r"(?:" + KEY_FILE + r"|secrets\.json|" + ENV_FILE + r"))"
               r"(?=[\s'\")|;&<>*,}]|$)")
SECRET_PLACE = r"(?i:Documents/Certificates|usersecrets)(?![^\s'\"]*\.md\b)"
COMMAND_START = r"(?:^|[;&|(\n])\s*(?:sudo\s+)?"
PRINTERS = "cat|head|tail|less|more|bat|strings|xxd|od|hexdump|base64|jq|grep|rg|awk|sed|pbcopy|open"
PRINTER = COMMAND_START + r"(?:" + PRINTERS + r")\b"
ARGUMENTS = r"(?:>&|[^;&|\n])*"

BASH_RULES = [
    (re.compile(COMMAND_START + r"dotnet\s+user-secrets\s+list\b"), "lists user secret values"),
    (re.compile(COMMAND_START + r"printenv\b"), "prints environment values"),
    (re.compile(COMMAND_START + r"env\s*(?:$|[;&|)\n])"), "prints environment values"),
    (re.compile(COMMAND_START + r"security\s+find-(?:generic|internet)-password\b" + ARGUMENTS
                + r"\s-[A-Za-z]*[wg][A-Za-z]*\b"), "prints a Keychain password"),
    (re.compile(PRINTER + ARGUMENTS + SECRET_FILE), "prints a key or secrets file"),
    (re.compile(PRINTER + ARGUMENTS + SECRET_PLACE), "prints a file from a secrets folder"),
]
READ_RULE = re.compile(SECRET_FILE + "|" + SECRET_PLACE, re.IGNORECASE)


def blocked_reason(data):
    if "toolCall" in data or "hookEventName" in data:
        args = (data.get("toolCall") or {}).get("args") or {}
        command = str(args.get("CommandLine") or "")
        path = str(args.get("AbsolutePath") or args.get("Path") or args.get("TargetFile") or "")
    else:
        tool_input = data.get("tool_input") or {}
        command = str(tool_input.get("command") or "")
        path = str(tool_input.get("file_path") or "")
    for rule, what in BASH_RULES:
        if command and rule.search(command):
            return what
    if path and READ_RULE.search(path):
        return "reads a key or secrets file"
    return None


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except Exception:
        return 0
    if not isinstance(data, dict):
        return 0
    is_antigravity = "toolCall" in data or "hookEventName" in data
    what = blocked_reason(data)
    if not what:
        if is_antigravity:
            print(json.dumps({"decision": "allow"}))
        return 0
    reason = (f"BLOCKED: this {what}. Secret values never go into the session: pass the file to the program by path, "
              "or use a script that prints only names. Ask the user if the value itself is truly needed.")
    if is_antigravity:
        print(json.dumps({"decision": "deny", "reason": reason}))
        return 0
    sys.stderr.write(reason + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
