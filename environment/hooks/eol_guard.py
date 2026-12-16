"""After an agent edits a file, put back the line endings the repository's .gitattributes asks for.

A PostToolUse hook for the edit tools: it checks the file the tool wrote, converts it when its endings differ from its
`eol` attribute, and tells the agent. Git decides what counts: `git ls-files --eol` gives the file's index and
working-tree endings and attributes, so ignored files, files git treats as binary and files already stored with CRLF in
the index are left alone. Files written by shell commands are not checked; git normalizes them when they are added. It
never blocks and stays silent outside a git repository.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
LARGEST_FILE = 5 * 1024 * 1024
GIT_TIMEOUT_SECONDS = 5
EOL_ENTRY = re.compile(r"i/(\S*)\s+w/(\S*)\s+attr/(.*?)\s*$")
NEWLINES = {"lf": "\n", "crlf": "\r\n"}


def git(root, *arguments):
    completed = subprocess.run(["git", "--no-optional-locks", "--literal-pathspecs", "-C", str(root), *arguments],
                               capture_output=True, timeout=GIT_TIMEOUT_SECONDS)
    return completed.stdout.decode("utf-8", errors="replace") if completed.returncode == 0 else None


def repository_root(folder):
    output = git(folder, "rev-parse", "--show-toplevel")
    return Path(output.strip()).resolve() if output else None


def inside(root, path):
    resolved = path.resolve()
    return resolved if resolved.is_file() and root in resolved.parents else None


def eol_entry(root, path):
    output = git(root, "ls-files", "--eol", "-z", "--cached", "--others", "--exclude-standard", "--",
                 path.relative_to(root).as_posix()) or ""
    match = EOL_ENTRY.match(output.partition("\t")[0])
    return match.groups() if match else None


def wanted_newline(index, worktree, attributes):
    settings = attributes.split()
    eol = next((setting[4:] for setting in settings if setting.startswith("eol=")), None)
    if eol not in NEWLINES or index in ("crlf", "mixed"):
        return None
    return NEWLINES[eol] if worktree in ("crlf", "lf", "mixed") and worktree != eol else None


def fix_endings(path, newline):
    if path.stat().st_size > LARGEST_FILE:
        return False
    data = path.read_bytes()
    if b"\0" in data:
        return False
    fixed = data.replace(b"\r\n", b"\n")
    if newline == "\r\n":
        fixed = fixed.replace(b"\n", b"\r\n")
    if fixed == data:
        return False
    path.write_bytes(fixed)
    return True


def main():
    event = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
    tool_input = event.get("tool_input") or {}
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    if event.get("tool_name") not in EDIT_TOOLS or not target:
        return
    folder = Path(event.get("cwd") or ".")
    root = repository_root(folder)
    path = inside(root, folder / target) if root else None
    entry = eol_entry(root, path) if path else None
    newline = wanted_newline(*entry) if entry else None
    if newline and fix_endings(path, newline):
        name = path.relative_to(root).as_posix()
        message = f"eol_guard restored the line endings .gitattributes asks for in {name}"
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
