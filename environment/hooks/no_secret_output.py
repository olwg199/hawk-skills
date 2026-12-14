"""Best-effort check for common commands and file reads that accidentally print secrets.

Match command text and paths without evaluating shell expressions or inspecting output. Templates such as
.env.example stay readable. Rule 28 in environment/rules.md applies even when this hook permits a command.
"""
import json
import re
import sys

NAME_START = r"(?:^|(?<=[\s/\\'\"=:(<{,*]))"
KEY_FILE = r"[\w*-]+(?:\.[\w-]+)*\.(?:p8|pem|key|p12|keystore|jks)"
ENV_FILE = r"\.env(?![\w.-]*\.(?:example|sample|template)\b)(?:\.[\w-]+)*"
SECRET_FILE = (r"(?i:" + NAME_START + r"(?:" + KEY_FILE + r"|secrets\.json|" + ENV_FILE + r"))"
               r"(?=[\s'\")|;&<>*,}]|$)")
SECRET_PLACE = r"(?i:Documents[/\\]Certificates|usersecrets)(?![^\s'\"]*\.md\b)"
COMMAND_START = r"(?:^|[;&|({\n])\s*(?:sudo\s+)?"
PRINTERS = "head|tail|less|more|bat|strings|xxd|od|hexdump|base64|jq|grep|rg|awk|sed|pbcopy|open"
POWERSHELL_PRINTERS = r"(?i:get-content|gc|cat|type|select-string|sls|format-hex)"
PRINTER = COMMAND_START + r"(?:" + PRINTERS + "|" + POWERSHELL_PRINTERS + r")\b"
ARGUMENTS = r"(?:>&|[^;&|\n])*"
ENV_LISTING = re.compile(
    COMMAND_START + r"""(get-childitem|gci|dir|ls|get-item|gi)\s+(?:-(?:literal)?path\s+)?['"]?env:[^;|&\n}]*""",
    re.IGNORECASE,
)
NAMES_ONLY = re.compile(r"\s*\|\s*(?:select-object|select)\s+(?:-expandproperty\s+)?name\s*(?=$|[;|}\n])", re.I)

ENV_OUTPUT = re.compile(
    r'(?:^|[;{\n])\s*(?:(?:write-output|write-host|write|echo)\s+)?'
    r'("?)\$(?:env:\w+|\{env:[^}\r\n]+\})\1[ \t]*(?=$|[;}\r\n]|#)',
    re.IGNORECASE,
)

BASH_RULES = [
    (ENV_OUTPUT, "prints environment values"),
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
    for listing in ENV_LISTING.finditer(command):
        if listing[1].lower() not in ("get-item", "gi") and re.search(r"\s-name(?:\s|$)", listing[0], re.I):
            continue
        if not NAMES_ONLY.match(command, listing.end()):
            return "prints environment values"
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
