"""After an agent edits files, put back the line endings the repository's .gitattributes asks for.

A PostToolUse hook: it checks the file an edit tool wrote, or the changed files a shell command touched in the last
two minutes, converts any whose endings differ from their `eol` attribute, and tells the agent which. It never blocks
and stays silent outside a git repository, for files without an `eol` attribute and for binary files.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
RECENT_SECONDS = 120
LARGEST_FILE = 5 * 1024 * 1024
GIT_TIMEOUT_SECONDS = 5


def git(root, *arguments):
    completed = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *arguments], capture_output=True,
                               timeout=GIT_TIMEOUT_SECONDS)
    return completed.stdout.decode("utf-8", errors="replace") if completed.returncode == 0 else None


def repository_root(folder):
    output = git(folder, "rev-parse", "--show-toplevel")
    return Path(output.strip()) if output else None


def recently_changed(root):
    output = git(root, "status", "--porcelain", "-z", "--untracked-files=all") or ""
    entries = output.split("\0")
    paths = []
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if len(entry) < 4 or entry[0] == "D" or entry[1] == "D":
            continue
        if entry[0] in "RC":
            index += 1
        paths.append(root / entry[3:])
    now = time.time()
    return [path for path in inside(root, paths) if now - path.stat().st_mtime <= RECENT_SECONDS]


def inside(root, paths):
    resolved = [path.resolve() for path in paths if path.is_file()]
    return [path for path in resolved if root in path.parents]


def wanted_endings(root, paths):
    relative = [path.relative_to(root).as_posix() for path in paths]
    output = git(root, "check-attr", "-z", "eol", "text", "--", *relative) or ""
    fields = output.split("\0")
    attributes = {}
    for name, attribute, value in zip(fields[0::3], fields[1::3], fields[2::3]):
        attributes.setdefault(name, {})[attribute] = value
    return {root / name: "\r\n" if values.get("eol") == "crlf" else "\n"
            for name, values in attributes.items()
            if values.get("eol") in ("lf", "crlf") and values.get("text") != "unset"}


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
    tool = event.get("tool_name", "")
    root = repository_root(event.get("cwd") or ".")
    if root is None:
        return
    root = root.resolve()
    if tool in EDIT_TOOLS:
        tool_input = event.get("tool_input") or {}
        target = tool_input.get("file_path") or tool_input.get("notebook_path")
        paths = inside(root, [Path(target)] if target else [])
    else:
        paths = recently_changed(root)
    if not paths:
        return
    fixed = [path for path, newline in wanted_endings(root, paths).items() if fix_endings(path, newline)]
    if fixed:
        names = ", ".join(path.relative_to(root).as_posix() for path in fixed)
        message = f"eol_guard restored the line endings .gitattributes asks for in: {names}"
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message}}))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
