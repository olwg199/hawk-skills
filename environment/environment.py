#!/usr/bin/env python3
"""Install the owner's agent environment (the hawk-skills environment/ folder) into the home folder, or check it.
Python 3.9 or later, standard library only.

  apply    (default) install rules and hooks, sync the managed Codex Auto-review policy, Git defaults and installed HawkBrowser
  check    report the state of every item and scan environment/ for private data; change nothing

Every home file this script manages is a plain copy, never a link:
  ~/.claude/CLAUDE.md, ~/.codex/AGENTS.md,  environment/rules.md + environment/<agent>/rules.md + this computer's own
  ~/.gemini/config/AGENTS.md                ~/.hawk-environment/local/common.md and <agent>.md (paths, tools; never in git)
  ~/.claude/hooks/hawk/*                    copies of environment/hooks/*
  ~/.claude/agents/*.md                    copies of environment/claude/agents/*.md
  ~/.codex/hooks/hawk/*                     copies of environment/hooks/*
  ~/.codex/agents/*.toml                    copies of environment/codex/agents/*.toml
  ~/.gemini/config/hooks/hawk/*             copies of environment/hooks/*
  ~/.githooks/*                             copies of environment/git-hooks/*
  ~/.claude/hawk-tools/*,                   tool instructions: copies of environment/tools/* and this computer's
  ~/.codex/hawk-tools/*,                    ~/.hawk-environment/local/tools/*; {tools} in the rules becomes the agent's
  ~/.hawk-environment/hawk-tools/*          folder (outside ~/.gemini/, which Antigravity's read_file boundary blocks)

A file is `ok` (same as the source), `missing`, `outdated` (this script wrote it and nobody changed it since) or `CHANGED`
(edited at home, or not written by this script). A copy folder that is a link, and another git core.hooksPath or
core.autocrlf, are also CHANGED; nothing is written through such a link. apply writes missing and outdated files; a CHANGED item is replaced
only when --replace names it (--replace alone names all), after the old one is moved to
~/.hawk-environment-backups/<time>/. Files this script wrote earlier whose source is gone are removed. The state file
~/.hawk-environment-state.json remembers what was written.
"""

import argparse
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent
HOME = Path.home()
STATE = HOME / ".hawk-environment-state.json"
BACKUPS = HOME / ".hawk-environment-backups"
LOCAL = HOME / ".hawk-environment" / "local"

# Rule files: agent name, home target and tool instructions folder. Built from environment/rules.md,
# environment/<agent>/rules.md, local/common.md and local/<agent>.md.
RULES = (
    ("claude", ".claude/CLAUDE.md", ".claude/hawk-tools"),
    ("codex", ".codex/AGENTS.md", ".codex/hawk-tools"),
    ("antigravity", ".gemini/config/AGENTS.md", ".hawk-environment/hawk-tools"),
)
TOOL_SOURCES = (REPO / "tools", LOCAL / "tools")
TOOLS_MARK = "{tools}"
TOOL_LINK = re.compile(r"\{tools\}/([\w-]+\.md)")
# Folders copied file by file: environment source -> home folder. Only the copied files belong to this script; other
# files in those folders (the user's own hooks) are left alone.
COPIES = (
    ("hooks", ".claude/hooks/hawk", ""),
    ("claude/agents", ".claude/agents", ".md"),
    ("hooks", ".codex/hooks/hawk", ""),
    ("codex/agents", ".codex/agents", ".toml"),
    ("hooks", ".gemini/config/hooks/hawk", ""),
    ("git-hooks", ".githooks", ""),
)
COPY_FOLDERS = [dst for _, dst, _ in COPIES] + [tools_dir for _, _, tools_dir in RULES]
CLAUDE_HOOK_FOLDER = ".claude/hooks/hawk"
CODEX_HOOK_FOLDER = ".codex/hooks/hawk"
CODEX_HOOKS = ("no_ai_in_pr.py", "no_secret_output.py")
INITIAL_AUTO_REVIEW_DIGEST = "8c07688842729a0efa8044b6ae30af1a1447227ded840730995d2bfc39a0377f"
HOOK_RUNNER = "import os,runpy,sys; p=sys.argv[1]; os.path.isfile(p) and runpy.run_path(p, run_name='__main__')"
AGY_HOOK_FOLDER = ".gemini/config/hooks/hawk"
# Hooks this script registers: (script, Claude Code matcher) for each event, and (named hook, script, Antigravity tools).
CLAUDE_HOOKS = (
    ("no_ai_in_pr.py", "Bash|PowerShell"),
    ("no_secret_output.py", "Bash|PowerShell|Read"),
)
CLAUDE_POST_HOOKS = (
    ("eol_guard.py", "Edit|Write|MultiEdit|NotebookEdit"),
)
AGY_HOOKS = (
    ("hawk-no-ai-in-pr", "no_ai_in_pr.py", ("run_command",)),
    ("hawk-no-secret-output", "no_secret_output.py", ("run_command", "view_file", "read_file")),
)
HOOKS_PATH = "core.hooksPath"
AUTOCRLF = "core.autocrlf"
GIT_SETTINGS = (HOOKS_PATH, AUTOCRLF)
# See docs/working-with-agents.md, "Maintaining these skills".
PACKAGED_MARKER = re.compile(r"\s*<!-- (Packaged from docs/|End of packaged section\.)")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_bytes(path):
    return path.read_bytes() if path.is_file() else None


def read_rules(path):
    """A rules file as text. A byte order mark (Windows PowerShell writes one) is dropped; a file that is not UTF-8 at all
    (PowerShell's > writes UTF-16) stops the run with a clear message before anything is changed."""
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise SystemExit(f"hawk-environment: {path} is not UTF-8 text; save it as UTF-8 and run again. Nothing was changed.")


def without_markers(text):
    return "".join(line for line in text.splitlines(keepends=True) if not PACKAGED_MARKER.match(line))


def rule_text(agent):
    """The home rule file before {tools} is filled in: shared rules, then this agent's rules, then this computer's
    shared and agent-specific local rules (each only when present)."""
    parts = [read_rules(REPO / "rules.md")]
    for extra in (REPO / agent / "rules.md", LOCAL / "common.md", LOCAL / f"{agent}.md"):
        if extra.is_file():
            parts.append(read_rules(extra))
    text = "\n\n".join(p.strip() for p in parts if p.strip()) + "\n"
    return without_markers(text)


def tool_files():
    """Tool instructions by file name from the .md files in environment/tools/ and this computer's local tools (other
    files, such as .DS_Store, are ignored), and a problem line for each local file whose name a shared one already uses
    (the shared one is installed)."""
    files, problems = {}, []
    for folder in TOOL_SOURCES:
        for path in sorted(folder.glob("*.md")):
            if path.name in files:
                problems.append(f"CLASH      ~/.hawk-environment/local/tools/{path.name} has the name of a file in "
                                "environment/tools/ and is not installed; rename it")
                continue
            files[path.name] = without_markers(read_rules(path)).encode("utf-8")
    return files, problems


def wanted():
    """Every managed home file ({path relative to home: wanted bytes}) and the problems found with tool instructions."""
    tools, problems = tool_files()
    files, named = {}, set()
    for agent, rel, tools_dir in RULES:
        text = rule_text(agent)
        named.update(TOOL_LINK.findall(text))
        files[rel] = text.replace(TOOLS_MARK, f"~/{tools_dir}").encode("utf-8")
        files.update({f"{tools_dir}/{name}": data for name, data in tools.items()})
    problems += [f"MISSING    {TOOLS_MARK}/{name} is named in the rules but is in neither environment/tools/ nor "
                 "~/.hawk-environment/local/tools/" for name in sorted(named - set(tools))]
    for src, dst, suffix in COPIES:
        for path in sorted((REPO / src).iterdir()):
            if path.is_file() and path.name.endswith(suffix):
                files[f"{dst}/{path.name}"] = path.read_bytes()
    return files, problems


def load_state():
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    state.setdefault("files", {})
    return state


def status(rel, want, state):
    """ok, missing, outdated (written by this script and unchanged since) or CHANGED."""
    if is_link(HOME / rel):
        return "CHANGED"
    have = read_bytes(HOME / rel)
    if have is None:
        return "missing"
    if have == want:
        return "ok"
    if state["files"].get(rel) == digest(have):
        return "outdated"
    return "CHANGED"


def backup(path, stamp):
    dest = BACKUPS / stamp / path.relative_to(HOME)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(path), str(dest))
    return f"~/{dest.relative_to(HOME).as_posix()}"


def is_link(path):
    """A symlink or a Windows junction (works before Python 3.12, which added os.path.isjunction)."""
    if path.is_symlink():
        return True
    try:
        return bool(os.lstat(path).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except (AttributeError, OSError):
        return False


def guard_links(dry, chosen, stamp):
    """A copy folder that is a link (to a dotfiles folder, say) is CHANGED: nothing is written through it unless --replace
    names it, which moves the link to the backups. Return (lines, problems, folders left as links)."""
    lines, problems, blocked = [], 0, set()
    for parent in reversed(Path(CODEX_HOOK_FOLDER).parents):
        if parent != Path(".") and is_link(HOME / parent):
            blocked.add(parent.as_posix())
            lines.append(f"SETTINGS   ~/{parent.as_posix()} is a link. Use a regular directory before applying "
                         "changes under it. The link and its target were left untouched.")
            problems += 1
            break
    for rel in COPY_FOLDERS:
        if any(rel.startswith(folder + "/") for folder in blocked):
            continue
        path = HOME / rel
        if not is_link(path):
            continue
        if chosen(f"~/{rel}") and not dry:
            lines.append(f"backed up  ~/{rel} -> {backup(path, stamp)}")
            continue
        problems += 1
        blocked.add(rel)
        lines.append(f"CHANGED    ~/{rel} is a link; nothing is written through it. apply --replace ~/{rel} moves it to "
                     "the backups")
    return lines, problems, blocked


def chooser(names):
    """Which CHANGED items --replace names: none (no --replace), all (--replace alone) or the listed ones (as ~/<path>,
    a full path under the home folder, core.hooksPath or core.autocrlf). Return (chosen(label), set of listed labels)."""
    if names is None:
        return (lambda label: False), set()
    if not names:
        return (lambda label: True), set()
    listed = set()
    home = HOME.as_posix().lower() + "/"
    for name in names:
        name = name.replace("\\", "/")
        if name.lower().startswith(home):
            name = "~/" + name[len(home):]
        listed.add(name if name in GIT_SETTINGS or name.startswith("~/") else "~/" + name.lstrip("/"))
    return (lambda label: label in listed), listed


def private_markers():
    """Strings that identify this computer or its user and must not appear in environment/."""
    marks = {str(HOME), HOME.as_posix(), HOME.name}
    if os.name == "nt":
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(1024)
            if ctypes.windll.kernel32.GetShortPathNameW(str(HOME), buf, 1024):
                marks.update({buf.value, Path(buf.value).name})
        except (AttributeError, OSError):
            pass
    return {m for m in marks if len(m) >= 3}


DRIVE_PATH = re.compile(r"\b[A-Za-z]:[\\/][^\s`'\"]*")


def privacy_scan():
    """Lines in environment/ that name this user, the home folder or an absolute drive path."""
    marks = private_markers()
    found = []
    for path in sorted(REPO.rglob("*")):
        if not path.is_file() or path.suffix == ".pyc":
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(lines, 1):
            hit = next((m for m in marks if m.lower() in line.lower()), None) or (DRIVE_PATH.search(line) or [None])[0]
            if hit:
                found.append(f"{path.relative_to(REPO).as_posix()}:{number} contains '{hit}'")
    return found


def hook_command(rel_script, runner):
    script = (HOME / rel_script).as_posix()
    return f'"{Path(sys.executable).as_posix()}" -I -c "{runner}" "{script}"'


def merge_json_settings(rel, update, dry, stamp, ok_line, dry_line, set_line):
    """Load ~/<rel> as a JSON object, apply update(want) in place, and check or write it with a backup."""
    path = HOME / rel
    try:
        raw = path.read_bytes() if path.is_file() else b"{}"
        data = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(data, dict):
            raise TypeError
        want = json.loads(json.dumps(data))
        update(want)
    except (ValueError, AttributeError, TypeError):
        return f"SETTINGS   ~/{rel} is not valid JSON or has an unexpected shape; left unchanged", True
    needs_utf8 = rel == ".codex/hooks.json" and raw.startswith(b"\xef\xbb\xbf")
    if want == data and not needs_utf8:
        return ok_line, False
    if dry:
        return dry_line, False
    saved = ""
    if path.is_file():
        dest = BACKUPS / stamp / path.relative_to(HOME)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
        saved = f" (old file backed up to ~/{dest.relative_to(HOME).as_posix()})"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(want, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return set_line + saved, False


def merge_settings(dry, stamp):
    """Make sure ~/.claude/settings.json has the no-AI-attribution keys and the hawk hooks; keep everything else.

    Return (report line, True when the file cannot be read). Only this script's own hook commands are replaced; the
    user's other hooks stay, even in the same matcher entry. The registered command runs the
    script only when it exists, because a missing script would exit 2, which Claude Code treats as "block" for every
    shell command. The old file is copied to the backups before it is rewritten."""
    def own_entries(scripts):
        return [{"matcher": matcher, "hooks": [{"type": "command",
                                                "command": hook_command(f"{CLAUDE_HOOK_FOLDER}/{script}", HOOK_RUNNER)}]}
                for script, matcher in scripts]

    def is_own(hook):
        return any(script in str(hook.get("command", "")) for script, _ in CLAUDE_HOOKS + CLAUDE_POST_HOOKS)

    def update(want):
        want["includeCoAuthoredBy"] = False
        want["attribution"] = {"commit": "", "pr": ""}
        hooks = want.setdefault("hooks", {})
        for event, scripts in (("PreToolUse", CLAUDE_HOOKS), ("PostToolUse", CLAUDE_POST_HOOKS)):
            kept = []
            for entry in hooks.get(event, []):
                if not entry.get("hooks"):
                    kept.append(entry)
                    continue
                others = [h for h in entry["hooks"] if not is_own(h)]
                if others:
                    kept.append({**entry, "hooks": others})
            hooks[event] = kept + own_entries(scripts)

    return merge_json_settings(
        ".claude/settings.json",
        update,
        dry,
        stamp,
        ok_line="settings.json already has the attribution keys and the hawk hooks",
        dry_line="settings.json needs the attribution keys or the hawk hooks (apply sets them)",
        set_line="settings.json: attribution keys and hawk hooks set",
    )


def is_python_launcher(prefix):
    if os.name == "nt":
        match = re.fullmatch(r"& '((?:[^']|'')+)'|\"([^\"]+)\"", prefix)
        if not match:
            return False
        executable = match[1].replace("''", "'") if match[1] else match[2]
    else:
        try:
            args = shlex.split(prefix)
        except ValueError:
            return False
        if len(args) != 1 or shlex.quote(args[0]) != prefix:
            return False
        executable = args[0]
    path = Path(executable)
    return path.is_absolute() and re.fullmatch(r"(?:pythonw?|pypy)[\d.]*t?(?:\.exe)?", path.name, re.I) is not None


def merge_codex_hooks(scripts, dry, stamp):
    rel = ".codex/hooks.json"
    if is_link(HOME / rel):
        return ("SETTINGS   ~/.codex/hooks.json is a link. Keep its target intact and replace the link with "
                "a regular copy of the settings before running apply again."), True
    commands = {}
    conflicts = set()
    for script in scripts:
        target = HOME / CODEX_HOOK_FOLDER / script
        if os.name == "nt":
            python = Path(sys.executable).as_posix().replace("'", "''")
            path = target.as_posix().replace("'", "''")
            suffix = f""" -I -c "{HOOK_RUNNER}" '{path}'"""
            legacy = f' -I -c "{HOOK_RUNNER}" "{target.as_posix()}"'
            commands[script] = (f"& '{python}'{suffix}", (suffix, legacy))
        else:
            suffix = " " + shlex.join(["-I", "-c", HOOK_RUNNER, str(target)])
            commands[script] = (shlex.quote(sys.executable) + suffix, (suffix,))

    def update(want):
        hooks = want.setdefault("hooks", {})
        entries = hooks.setdefault("PreToolUse", [])
        if not isinstance(entries, list):
            raise TypeError
        missing = dict(commands)
        for entry in entries:
            actions = entry.get("hooks")
            if not isinstance(actions, list):
                raise TypeError
            if entry.get("matcher") != "^Bash$":
                continue
            for action in actions:
                if action.get("type") != "command":
                    continue
                current = action.get("command", "")
                if "commandWindows" in action and "command_windows" in action:
                    raise TypeError
                override = action.get("commandWindows", action.get("command_windows")) if os.name == "nt" else None
                for script, (command, suffixes) in commands.items():
                    suffix = next((tail for tail in suffixes if tail in current), None)
                    if suffix is None and not (override and any(tail in override for tail in suffixes)):
                        continue
                    missing.pop(script, None)
                    if action.get("async") or (override is not None and override != command):
                        conflicts.add(script)
                    elif override is None and current != command:
                        if current.endswith(suffix) and is_python_launcher(current.removesuffix(suffix)):
                            action["command"] = command
                        else:
                            conflicts.add(script)
        if missing:
            actions = [{"type": "command", "command": cmd} for cmd, _ in missing.values()]
            entries.append({"matcher": "^Bash$", "hooks": actions})

    line, problem = merge_json_settings(
        rel, update, dry, stamp,
        ok_line="~/.codex/hooks.json already has {scripts}",
        dry_line="~/.codex/hooks.json needs an update for {scripts} (apply sets them)",
        set_line="~/.codex/hooks.json: registered {scripts}. Review and trust them in the CLI with /hooks",
    )
    if problem:
        return line, True
    names = ", ".join(script for script in commands if script not in conflicts)
    if conflicts:
        issue = (f"SETTINGS   ~/.codex/hooks.json: conflicting settings for {', '.join(sorted(conflicts))} left unchanged. "
                 "Use synchronous hooks, check commandWindows or command_windows and keep custom steps in separate hooks.")
        line = f"{issue}\n  {line}" if names else issue
    return line.replace("{scripts}", names, 1), bool(conflicts)


def merge_antigravity_hooks(dry, stamp):
    """Make sure ~/.gemini/config/hooks.json has the hawk hooks; keep every other named hook untouched."""
    runner = ("import json,os,runpy,sys; p=sys.argv[1]; "
              "runpy.run_path(p, run_name='__main__') if os.path.isfile(p) else print(json.dumps({'decision':'allow'}))")

    def update(want):
        for name, script, tools in AGY_HOOKS:
            command = hook_command(f"{AGY_HOOK_FOLDER}/{script}", runner)
            want[name] = {
                "PreToolUse": [{"matcher": tool, "hooks": [{"type": "command", "command": command}]} for tool in tools]
            }

    return merge_json_settings(
        ".gemini/config/hooks.json",
        update,
        dry,
        stamp,
        ok_line="hooks.json already has the hawk hooks",
        dry_line="hooks.json needs the hawk hooks (apply sets them)",
        set_line="hooks.json: hawk hooks set",
    )


def bundled_auto_review():
    cli = shutil.which("codex")
    if not cli:
        raise FileNotFoundError("Codex CLI unavailable")
    result = subprocess.run([cli, "debug", "models", "--bundled"], cwd=HOME, capture_output=True,
                            check=True, timeout=15)
    models = json.loads(result.stdout)["models"]
    reviewer, = [model for model in models if model["slug"] == "codex-auto-review"]
    policy = reviewer["model_messages"]["auto_review"]["policy"]
    if not isinstance(policy, str) or not policy.strip() or "## Social media publishing" in policy:
        raise ValueError("Unexpected Auto-review policy")
    return policy


def sync_auto_review(dry, state, extra):
    path = HOME / ".codex/config.toml"
    label = "Codex auto_review.policy"
    skipped = f"ok         {label} not configured"
    if is_link(path) or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1)):
        return f"SETTINGS   {label}: expected a regular config file, left untouched", True
    try:
        raw = read_bytes(path)
        if raw is None or b"auto_review" not in raw or b"policy" not in raw:
            return skipped, False
        import tomllib
        config = tomllib.loads(raw.decode("utf-8"))
        current = config.get("auto_review", {}).get("policy")
        if current is None:
            return skipped, False
        if not extra or not isinstance(current, str):
            raise ValueError("Invalid Auto-review policy")
        wanted = bundled_auto_review() + "\n\n" + extra + "\n"
        if current == wanted:
            state["auto_review"] = digest(current.encode())
            return f"ok         {label}", False
        if digest(current.encode()) != state.get("auto_review", INITIAL_AUTO_REVIEW_DIGEST):
            return f"SETTINGS   {label}: custom or edited policy, left untouched", True
        newline = b"\r\n" if b"'''\r\n" in raw else b"\n"
        old = ("'''\n" + current + "'''").encode().replace(b"\n", newline)
        if raw.count(old) != 1 or "'''" in wanted:
            raise ValueError("Unsupported policy format")
        new = ("'''\n" + wanted + "'''").encode().replace(b"\n", newline)
        updated = raw.replace(old, new)
        config["auto_review"]["policy"] = wanted
        if tomllib.loads(updated.decode("utf-8")) != config:
            raise ValueError("Unexpected settings change")
        if dry:
            return f"outdated   {label} (apply updates it)", False
        with tempfile.TemporaryDirectory(dir=path.parent) as folder:
            temp = Path(folder) / path.name
            temp.write_bytes(updated)
            temp.chmod(stat.S_IMODE(path.stat().st_mode))
            if is_link(path) or path.read_bytes() != raw:
                return f"SETTINGS   {label}: config changed during sync, left untouched", True
            temp.replace(path)
        state["auto_review"] = digest(wanted.encode())
        return f"installed  {label}", False
    except ImportError:
        return f"SETTINGS   {label}: Python 3.11+ required for TOML, left untouched", True
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError):
        return f"SETTINGS   {label}: cannot safely sync config and bundled policy, left untouched", True


def git_setting(name, want, same, dry, replace, state):
    """Set a global git setting. Return (report line, True when another value is set and needs --replace)."""
    cur = subprocess.run(["git", "config", "--global", "--get", name], capture_output=True, text=True).stdout.strip()
    if cur and same(cur):
        return f"git {name} already {want}", False
    if cur and not replace:
        return f"CHANGED    git {name} is {cur}; apply --replace {name} sets {want} and saves the old value", True
    if dry:
        return f"git {name} is not set (apply sets {want})", False
    if cur:
        state[f"previous {name}"] = cur
    subprocess.run(["git", "config", "--global", name, want], check=True)
    return f"git {name} set to {want}" + (f" (was {cur}, saved in ~/{STATE.name})" if cur else ""), False


def git_hooks_path(dry, replace, state):
    same = lambda cur: Path(os.path.expanduser(cur)).resolve() == (HOME / ".githooks").resolve()
    return git_setting(HOOKS_PATH, "~/.githooks", same, dry, replace, state)


def git_autocrlf(dry, replace, state):
    """LF in every repository: git turns CRLF into LF on commit and checks files out as stored."""
    return git_setting(AUTOCRLF, "input", lambda cur: cur.lower() == "input", dry, replace, state)


BROWSER = ".local/share/hawk-tools/browser"
BROWSER_METADATA = ("package.json", "package-lock.json", "LICENSE")


class BrowserUpdateError(Exception):
    pass


def browser_path(name):
    return name in BROWSER_METADATA or (
        name.startswith(("src/", "extension/")) and
        all(re.fullmatch(r"[a-zA-Z0-9_.-]+", part) and part not in (".", "..") for part in name.split("/"))
    )


def browser_source(local):
    root = REPO.parent / "tools/browser"
    if local:
        paths = (path.relative_to(root).as_posix() for folder in ("src", "extension")
                 for path in (root / folder).rglob("*") if path.is_file())

        def read(name):
            path = root / name
            if not path.resolve().is_relative_to(root.resolve()):
                raise ValueError("Invalid HawkBrowser source path")
            return path.read_bytes()
    else:
        archive = subprocess.run(
            ["git", "archive", "--format=zip", "HEAD:tools/browser", "src", "extension", *BROWSER_METADATA],
            cwd=REPO.parent, check=True, capture_output=True)
        snapshot = zipfile.ZipFile(io.BytesIO(archive.stdout))
        paths = snapshot.namelist()
        read = snapshot.read
    files = {name: read(name) for name in BROWSER_METADATA}
    package = json.loads(files["package.json"])
    if package["name"] != "hawkbrowser":
        raise ValueError("Unexpected package")
    for name in package["files"]:
        if name.startswith("scripts/"):
            continue
        if not browser_path(name):
            raise ValueError("Invalid package file")
        files[name] = read(name)
    if not {"src/mcp-server.js", "src/bridge.js", "extension/manifest.json"} <= files.keys():
        raise ValueError("Incomplete HawkBrowser package")
    missing = sorted(name for name in paths if name.lower().endswith((".js", ".mjs", ".cjs")) and name not in files)
    if missing:
        raise BrowserUpdateError("Missing modules in package.json files: " + ", ".join(missing))
    return files


def browser_dependencies_current(root, lock):
    for name, info in json.loads(lock)["packages"].items():
        if not name:
            continue
        if not re.fullmatch(r"node_modules/(?:@[\w.-]+/)?[\w.-]+(?:/node_modules/(?:@[\w.-]+/)?[\w.-]+)*", name) or ".." in name:
            raise ValueError("Invalid dependency path")
        try:
            installed = json.loads((root / name / "package.json").read_bytes())
        except (OSError, ValueError):
            return False
        if not isinstance(installed, dict) or installed.get("version") != info["version"]:
            return False
    return True


def replace_browser_files(root, stage, updates, dependencies, conflicts, saved):
    moved = []
    names = set(updates)
    if dependencies:
        names.add("node_modules")
    try:
        for name in sorted(names):
            target = root / name
            incoming = stage / name
            previous = stage / "previous" / name
            if any(is_link(path) for path in (target, *target.parents) if path.is_relative_to(HOME) and path != HOME):
                raise BrowserUpdateError(f"Link appeared during update: {name}")
            if name in updates and target.exists() and not target.is_file():
                raise BrowserUpdateError(f"File changed during update: {name}. Run check again.")
            previous.parent.mkdir(parents=True, exist_ok=True)
            installing = incoming.exists()
            moved.append((target, previous, incoming, installing))
            if target.exists():
                target.replace(previous)
            if name in updates and read_bytes(previous) != updates[name]:
                raise BrowserUpdateError(f"File changed during update: {name}. Run check again.")
            if name in conflicts:
                (saved / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(previous, saved / name)
            if installing:
                target.parent.mkdir(parents=True, exist_ok=True)
                incoming.replace(target)
    except (OSError, KeyboardInterrupt, BrowserUpdateError):
        for target, previous, incoming, installing in reversed(moved):
            if installing and not incoming.exists() and target.exists():
                target.replace(incoming)
            if previous.exists():
                previous.replace(target)
        raise


def install_browser(root, files, updates, dependencies, conflicts, stamp):
    with tempfile.TemporaryDirectory(dir=root.parent) as folder:
        stage = Path(folder)
        for name in updates.keys() | {"package.json", "package-lock.json"}:
            if name in files:
                (stage / name).parent.mkdir(parents=True, exist_ok=True)
                (stage / name).write_bytes(files[name])
        if dependencies:
            npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
            if not npm:
                raise OSError("npm unavailable")
            subprocess.run([npm, "ci", "--ignore-scripts", "--no-fund", "--no-audit"], cwd=stage,
                           capture_output=True, check=True)
            if not browser_dependencies_current(stage, files["package-lock.json"]):
                raise ValueError("Incomplete dependency installation")
        replace_browser_files(root, stage, updates, dependencies, conflicts, BACKUPS / stamp / BROWSER)


def sync_browser(dry, local, replace, state, stamp):
    root = HOME / BROWSER
    label = f"~/{BROWSER}"
    source = "working tree" if local else "HEAD"
    if not root.exists():
        return ["ok         HawkBrowser not installed, skipped"], False
    if any(is_link(path) for path in (root, *root.parents) if path.is_relative_to(HOME) and path != HOME):
        return ["SETTINGS   HawkBrowser runtime path contains a link, skipped"], True
    if not (root / "package.json").is_file():
        if state.get("browser") or (root / "src/bridge.js").is_file():
            return ["SETTINGS   Incomplete HawkBrowser installation: restore package.json and retry."], True
        return ["ok         HawkBrowser not installed, skipped"], False
    files = browser_source(local)
    previous = state.get("browser", {})
    if not isinstance(previous, dict):
        raise ValueError("Invalid HawkBrowser state")
    updates, conflicts = {}, set()
    for name in sorted(files.keys() | previous.keys() | {"node_modules"}):
        if name != "node_modules" and not browser_path(name):
            raise ValueError("Invalid managed path")
        target = root / name
        if any(is_link(path) for path in (target, *target.parents) if path.is_relative_to(root)):
            return [f"SETTINGS   HawkBrowser link at {name}, skipped"], True
        if name == "node_modules":
            if target.exists() and not target.is_dir():
                return ["SETTINGS   HawkBrowser node_modules is not a directory, skipped"], True
            continue
        if target.exists() and not target.is_file():
            return [f"SETTINGS   HawkBrowser expected a file at {name}, skipped"], True
        have = read_bytes(target)
        if have == files.get(name):
            continue
        updates[name] = have
        if have is not None and previous.get(name) != digest(have):
            conflicts.add(name)
    if json.loads((root / "package.json").read_bytes())["name"] != "hawkbrowser":
        return ["SETTINGS   Unrecognized HawkBrowser installation, skipped"], True
    dependencies = "package-lock.json" in updates or not browser_dependencies_current(root, files["package-lock.json"])
    if conflicts and not replace:
        return [f"CHANGED    {label} (HawkBrowser vs {source}: {', '.join(sorted(conflicts))}). "
                f"apply --replace {label} backs up and replaces these files"], True
    lines = []
    if updates or dependencies:
        if dry:
            detail = " including npm ci" if dependencies else ""
            return [f"outdated   HawkBrowser ({source}, apply updates it{detail})"], False
        install_browser(root, files, updates, dependencies, conflicts, stamp)
        if conflicts:
            lines.append(f"backed up  {label} -> ~/.hawk-environment-backups/{stamp}/{BROWSER}")
        lines.append(f"installed  HawkBrowser ({source}). Reload HawkBrowser in chrome://extensions and restart MCP clients.")
    else:
        lines.append(f"ok         HawkBrowser ({source})")
    if not dry:
        state["browser"] = {name: digest(data) for name, data in files.items()}
    return lines, False


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", nargs="?", default="apply", choices=("apply", "check"))
    parser.add_argument("--browser-local", action="store_true", help="use the working tree instead of HEAD for HawkBrowser")
    parser.add_argument("--replace", nargs="*", metavar="ITEM",
                        help="apply: also replace these CHANGED items (~/<path>, core.hooksPath or core.autocrlf; none listed: all), "
                             "backed up first")
    args = parser.parse_args()
    dry = args.mode == "check"
    chosen, listed = chooser(None if dry else args.replace)
    state = load_state()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    # The wanted files first, so an unreadable rules file stops the run before anything is written; then the settings,
    # because the hook command they register is safe even while its script is not copied yet.
    all_files, tool_problems = wanted()
    try:
        publishing_rules = read_rules(REPO / "codex/auto-review.md").strip()
    except OSError:
        publishing_rules = None
    settings_line, settings_problem = merge_settings(dry, stamp)
    agy_hooks_line, agy_hooks_problem = merge_antigravity_hooks(dry, stamp)
    link_lines, link_problems, blocked = guard_links(dry, chosen, stamp)
    lines = [settings_line, agy_hooks_line] + link_lines + tool_problems
    problems = int(settings_problem) + int(agy_hooks_problem) + link_problems + len(tool_problems)
    known = {f"~/{rel}" for rel in COPY_FOLDERS} | set(GIT_SETTINGS)

    files = {rel: want for rel, want in all_files.items() if not any(rel.startswith(b + "/") for b in blocked)}
    codex_scripts = {f"{CODEX_HOOK_FOLDER}/{name}": name for name in CODEX_HOOKS
                     if f"{CODEX_HOOK_FOLDER}/{name}" in files}
    for rel, want in files.items():
        st = status(rel, want, state)
        dst = HOME / rel
        known.add(f"~/{rel}")
        if st == "ok":
            lines.append(f"ok         ~/{rel}")
            state["files"][rel] = digest(want)
            continue
        if st == "CHANGED" and not chosen(f"~/{rel}"):
            codex_scripts.pop(rel, None)
            problems += 1
            lines.append(f"CHANGED    ~/{rel} was edited at home or not written by this script; apply --replace ~/{rel} "
                         "backs it up and replaces it")
            continue
        if dry:
            lines.append(f"{st:<10} ~/{rel} (apply writes it)")
            continue
        if st == "CHANGED":
            lines.append(f"backed up  ~/{rel} -> {backup(dst, stamp)}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(want)
        if rel.startswith(".githooks/") and os.name != "nt":
            dst.chmod(0o755)
        state["files"][rel] = digest(want)
        lines.append(f"installed  ~/{rel}")

    if codex_scripts:
        line, problem = merge_codex_hooks(codex_scripts.values(), dry, stamp)
        lines.append(line)
        problems += problem

    if ".codex" not in blocked:
        line, problem = sync_auto_review(dry, state, publishing_rules)
        lines.append(line)
        problems += problem

    # Files written earlier whose source is gone (a hook dropped from environment/): removed unless edited since.
    for rel in sorted(set(state["files"]) - set(all_files)):
        if any(rel.startswith(b + "/") for b in blocked) or is_link(HOME / rel):
            continue
        have = read_bytes(HOME / rel)
        if dry:
            if have is not None and digest(have) == state["files"][rel]:
                lines.append(f"stale      ~/{rel} (no longer in environment/; apply removes it)")
            continue
        if have is not None and digest(have) == state["files"][rel]:
            (HOME / rel).unlink()
            lines.append(f"removed    ~/{rel} (no longer in environment/)")
        state["files"].pop(rel)

    if ".githooks" in blocked:
        lines.append(f"git {HOOKS_PATH} not changed while ~/.githooks is a link")
    else:
        line, problem = git_hooks_path(dry, chosen(HOOKS_PATH), state)
        lines.append(line)
        problems += problem
    line, problem = git_autocrlf(dry, chosen(AUTOCRLF), state)
    lines.append(line)
    problems += problem
    known.add(f"~/{BROWSER}")
    try:
        browser_lines, problem = sync_browser(dry, args.browser_local, chosen(f"~/{BROWSER}"), state, stamp)
        lines.extend(browser_lines)
        problems += problem
    except BrowserUpdateError as error:
        lines.append(f"SETTINGS   HawkBrowser {args.mode} failed. {error}")
        problems += 1
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        lines.append(f"SETTINGS   HawkBrowser {args.mode} failed ({type(error).__name__}). Check the source, runtime and npm.")
        problems += 1
    for name in sorted(listed - known):
        problems += 1
        lines.append(f"UNKNOWN    --replace {name}: no such item (use ~/<path> as printed, {HOOKS_PATH} or {AUTOCRLF})")
    for agent, _, _ in RULES:
        if not (LOCAL / "common.md").is_file() and not (LOCAL / f"{agent}.md").is_file():
            lines.append(f"note       no local rules for {agent}: ~/.hawk-environment/local/{agent}.md is missing")

    private = privacy_scan()
    lines += [f"PRIVATE    {hit} (move it to the local rules before pushing)" for hit in private]

    if not dry:
        STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print(f"hawk-environment {args.mode}")
    for line in lines:
        print("  " + line)
    if problems:
        print(f"{problems} item(s) need a decision; nothing CHANGED was replaced unless --replace named it. apply "
              "--replace <item> backs an item up and replaces it; --replace alone does that for all.")
    if private:
        print(f"{len(private)} line(s) in environment/ name this computer or its user: do not push until they are moved.")
    return 1 if problems or private else 0


if __name__ == "__main__":
    raise SystemExit(main())
