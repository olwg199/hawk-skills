#!/usr/bin/env python3
import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Optional

REPO_DIR = Path(os.path.abspath(os.path.dirname(__file__)))
SKILLS_DIR = REPO_DIR / "skills"
TOOLS_DIR = REPO_DIR / "tools"
PUBLIC_REMOTE_URL = "https://github.com/olwg199/hawk-skills.git"
SSH_PUSH_REMOTE_URL = "git@github.com:olwg199/hawk-skills.git"
SSH_ORIGIN_URLS = {"git@github.com:olwg199/hawk-skills.git", "ssh://git@github.com/olwg199/hawk-skills.git"}
HOME = Path.home()
CLAUDE_COMMANDS_MANIFEST = HOME / ".hawk-skills-claude-commands"
CLAUDE_SKILLS_MANIFEST = HOME / ".hawk-skills-claude-skills"
CODEX_SKILLS_MANIFEST = HOME / ".hawk-skills-codex-skills"
ANTIGRAVITY_SKILLS_MANIFEST = HOME / ".hawk-skills-antigravity-skills"
LEGACY_COMMAND_NAMES = ("quick-review", "hawk-skills-update", "h-quick-review", "h-skills-update")
WINDOWS = os.name == "nt"
COPY_MARKER = ".hawk-skills-copy"
SKILL_NAME = re.compile(r"hawk-[a-z0-9]+(?:-[a-z0-9]+)*")


def ok(message: str) -> None:
    print(f"  ✓ {message}")


def skill_names() -> list:
    return sorted(path.name for path in SKILLS_DIR.iterdir() if (path / "SKILL.md").is_file())


def skill_exists(name: str) -> bool:
    return (SKILLS_DIR / name / "SKILL.md").is_file()


def link_target(path: Path) -> Optional[str]:
    try:
        target = os.readlink(path)
    except (OSError, ValueError):
        return None
    target = target[4:] if target.startswith("\\\\?\\") else target
    return os.path.abspath(os.path.join(path.parent, target))


def is_link(path: Path) -> bool:
    return link_target(path) is not None


def skill_name_from_target(target: str) -> Optional[str]:
    skills_prefix = os.path.normcase(str(SKILLS_DIR)) + os.sep
    if not os.path.normcase(target).startswith(skills_prefix):
        return None
    return re.split(r"[\\/]", target[len(skills_prefix):])[0] or None


def linked_skill_name(path: Path) -> Optional[str]:
    target = link_target(path)
    return skill_name_from_target(target) if target else None


def remove_link(path: Path) -> None:
    try:
        path.unlink()
    except (IsADirectoryError, PermissionError):
        path.rmdir()


def read_manifest(manifest_path: Path) -> list:
    if not manifest_path.is_file():
        return []
    lines = manifest_path.read_text(encoding="utf-8", errors="replace").splitlines()
    return [line.strip() for line in lines if line.strip()]


def is_copied_command(path: Path) -> bool:
    return path.is_file() and not is_link(path)


def names_itself(path: Path, names_pattern: str) -> bool:
    text = path.read_text(encoding="utf-8", errors="replace")
    return re.search(rf"^name: ({names_pattern})$", text, re.MULTILINE) is not None


def remove_stale_skill_links(link_dir: Path) -> None:
    if not link_dir.is_dir():
        return
    for path in link_dir.iterdir():
        skill_name = linked_skill_name(path)
        if skill_name and not skill_exists(skill_name):
            remove_link(path)


def remove_legacy_copied_commands(commands_dir: Path) -> None:
    if not commands_dir.is_dir():
        return
    # TODO(next-commit): remove this temporary prefix migration cleanup.
    # One-time migration for old unprefixed and h-prefixed skill commands.
    for name in LEGACY_COMMAND_NAMES:
        path = commands_dir / f"{name}.md"
        if is_copied_command(path) and names_itself(path, f"{name}|Hawk Quick Review|Hawk Skills Update"):
            path.unlink()


def remove_stale_copied_commands(commands_dir: Path) -> None:
    for name in read_manifest(CLAUDE_COMMANDS_MANIFEST):
        path = commands_dir / f"{name}.md"
        if not skill_exists(name) and is_copied_command(path):
            path.unlink()


def remove_claude_command_mirrors(commands_dir: Path) -> None:
    if commands_dir.is_dir():
        for path in commands_dir.iterdir():
            if linked_skill_name(path):
                remove_link(path)
        # TODO(next-commit): remove this copied mirror cleanup after one migration cycle.
        for name in skill_names():
            path = commands_dir / f"{name}.md"
            if is_copied_command(path) and names_itself(path, re.escape(name)):
                path.unlink()
        for name in read_manifest(CLAUDE_COMMANDS_MANIFEST):
            path = commands_dir / f"{name}.md"
            if is_copied_command(path):
                path.unlink()
    CLAUDE_COMMANDS_MANIFEST.unlink(missing_ok=True)


def set_directory_link(path: Path, target: Path) -> None:
    if is_link(path):
        remove_link(path)
    elif path.exists():
        sys.exit(f"Refusing to replace non-link directory: {path}")
    if WINDOWS:
        import _winapi
        try:
            _winapi.CreateJunction(str(target), str(path))
            return
        except OSError:
            pass
    os.symlink(target, path, target_is_directory=True)


def set_file_link_or_copy(path: Path, target: Path) -> None:
    if is_link(path):
        remove_link(path)
    elif path.is_file():
        path.unlink()
    try:
        os.symlink(target, path)
    except OSError:
        shutil.copyfile(target, path)


def install_claude_code(mirror_commands: bool) -> None:
    print("Installing for Claude Code...")
    commands_dir = HOME / ".claude" / "commands"
    skills_dir = HOME / ".claude" / "skills"
    commands_dir.mkdir(parents=True, exist_ok=True)
    remove_legacy_copied_commands(commands_dir)
    if mirror_commands:
        remove_stale_skill_links(commands_dir)
        remove_stale_copied_commands(commands_dir)
    else:
        remove_claude_command_mirrors(commands_dir)

    names = skill_names()
    if mirror_commands:
        for name in names:
            set_file_link_or_copy(commands_dir / f"{name}.md", SKILLS_DIR / name / "SKILL.md")
            ok(f"command: /{name}")
        CLAUDE_COMMANDS_MANIFEST.write_text("".join(f"{name}\n" for name in names), encoding="utf-8")

    copy_skills(skills_dir, CLAUDE_SKILLS_MANIFEST, label="skill:   /{name} (agent + slash command)")


def skill_contents(folder: Path) -> Optional[dict]:
    def raise_walk_error(error: OSError) -> None:
        raise error

    contents = {}
    for directory, folders, files in os.walk(folder, onerror=raise_walk_error):
        for name in folders + files:
            path = Path(directory) / name
            relative = path.relative_to(folder).as_posix()
            if is_link(path) or not (path.is_dir() or path.is_file()):
                return None
            if relative != COPY_MARKER:
                contents[relative] = None if path.is_dir() else hashlib.sha256(path.read_bytes()).hexdigest()
    return contents


def matches_git_skill(name: str, contents: dict) -> bool:
    if not shutil.which("git") or not (REPO_DIR / ".git").exists():
        return False
    for revision in ("HEAD", "HEAD^"):
        result = subprocess.run(["git", "-C", str(REPO_DIR), "archive", "--format=zip",
                                 f"{revision}:skills/{name}"], capture_output=True)
        if result.returncode:
            continue
        with zipfile.ZipFile(io.BytesIO(result.stdout)) as archive:
            expected = {entry.filename.rstrip("/"): None if entry.is_dir()
                        else hashlib.sha256(archive.read(entry)).hexdigest() for entry in archive.infolist()}
        if contents == expected:
            return True
    return False


def copy_signature(name: str, contents: dict) -> bytes:
    return json.dumps([name, contents], sort_keys=True).encode("utf-8")


def owns_skill(folder: Path, tracked: set) -> bool:
    marker = folder / COPY_MARKER
    if not folder.is_dir() or is_link(folder) or is_link(marker):
        return False
    has_marker = marker.exists()
    if not has_marker and (folder.name not in tracked or not (folder / "SKILL.md").is_file()):
        return False
    contents = skill_contents(folder)
    if contents is None:
        return False
    if has_marker:
        return marker.is_file() and marker.read_bytes() == copy_signature(folder.name, contents)
    source = SKILLS_DIR / folder.name
    return (source.is_dir() and contents == skill_contents(source)) or matches_git_skill(folder.name, contents)


def check_skill_destination(dest: Path, tracked: set) -> None:
    if is_link(dest):
        if linked_skill_name(dest) != dest.name:
            sys.exit(f"Refusing to replace unrelated link: {dest}")
    elif dest.exists() and not owns_skill(dest, tracked):
        sys.exit(f"Refusing to replace untracked directory: {dest}")


@contextlib.contextmanager
def staging_with_inherited_access(parent: Path):
    with tempfile.TemporaryDirectory(dir=parent) as owner_only_folder:
        folder = Path(owner_only_folder)
        folder.rmdir()
        folder.mkdir()
        yield folder


def copy_skills(target_dir: Path, manifest_path: Path, label: str = "skill: /{name}") -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    tracked = set(read_manifest(manifest_path))
    names = skill_names()
    for name in tracked.union(names):
        if not SKILL_NAME.fullmatch(name):
            sys.exit(f"Invalid skill name: {name!r}")
    for name in names:
        check_skill_destination(target_dir / name, tracked)

    remove_stale_skill_links(target_dir)
    for stale_copy in target_dir.iterdir():
        if not SKILL_NAME.fullmatch(stale_copy.name) or stale_copy.name in names:
            continue
        try:
            if is_link(stale_copy) or not stale_copy.is_dir():
                continue
            if stale_copy.name not in tracked and not (stale_copy / COPY_MARKER).is_file():
                continue
            verified = owns_skill(stale_copy, tracked)
        except OSError as error:
            print(f"Keeping unverified directory: {stale_copy} ({error})")
            continue
        if verified:
            shutil.rmtree(stale_copy)
        else:
            print(f"Keeping unverified directory: {stale_copy}")

    for name in names:
        dest = target_dir / name
        with staging_with_inherited_access(target_dir) as staging:
            prepared = staging / name
            shutil.copytree(SKILLS_DIR / name, prepared, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            contents = skill_contents(prepared)
            if contents is None:
                sys.exit(f"Unexpected entry in skill: {prepared}")
            (prepared / COPY_MARKER).write_bytes(copy_signature(name, contents))
            check_skill_destination(dest, tracked)
            previous = staging / "previous"
            if dest.exists() or is_link(dest):
                dest.rename(previous)
            try:
                prepared.rename(dest)
            except OSError:
                if previous.exists() or is_link(previous):
                    previous.rename(dest)
                raise
        ok(label.format(name=name))

    with tempfile.TemporaryDirectory(dir=manifest_path.parent) as staging:
        pending = Path(staging) / manifest_path.name
        pending.write_bytes("".join(f"{name}\n" for name in names).encode("utf-8"))
        pending.replace(manifest_path)


def install_skill_copies(agent_name: str, target_dir: Path, manifest_path: Path) -> None:
    print(f"Installing for {agent_name}...")
    copy_skills(target_dir, manifest_path)


def any_exists(*paths: Path) -> bool:
    return any(path.exists() for path in paths)


def any_command(*names: str) -> bool:
    return any(shutil.which(name) for name in names)


def has_claude_code() -> bool:
    return (HOME / ".claude").is_dir() or (HOME / ".claude.json").is_file() or any_command("claude")


def has_codex() -> bool:
    return ((HOME / ".codex").is_dir() or any_command("codex")
            or any_exists(Path("/Applications/Codex.app"), HOME / "Applications" / "Codex.app"))


def has_antigravity() -> bool:
    app_folders = [Path("/Applications/Antigravity.app"), HOME / "Applications" / "Antigravity.app"]
    if os.environ.get("LOCALAPPDATA"):
        app_folders.append(Path(os.environ["LOCALAPPDATA"], "Programs", "Antigravity"))
    if os.environ.get("ProgramFiles"):
        app_folders.append(Path(os.environ["ProgramFiles"], "Antigravity"))
    return (HOME / ".gemini").is_dir() or any_command("agy", "antigravity") or any_exists(*app_folders)


def save_repo_path() -> None:
    (HOME / ".hawk-skills-repo").write_text(f"{REPO_DIR}\n", encoding="utf-8")
    ok("repo path saved to ~/.hawk-skills-repo")


def link_tools() -> None:
    set_directory_link(HOME / ".hawk-tools", TOOLS_DIR)
    ok("tools linked at ~/.hawk-tools")


def normalize_origin_remote() -> None:
    def git(*arguments: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(REPO_DIR), *arguments], capture_output=True, text=True)

    if git("rev-parse", "--git-dir").returncode != 0:
        return
    if git("remote", "get-url", "origin").stdout.strip() in SSH_ORIGIN_URLS:
        git("remote", "set-url", "origin", PUBLIC_REMOTE_URL)
        git("remote", "set-url", "--push", "origin", SSH_PUSH_REMOTE_URL)
        ok("origin fetch switched to HTTPS; push preserved over SSH")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="install.sh / install.ps1",
        description="Detect installed agents (Claude Code, Codex, Antigravity) and install tracked copies of the skills into each. "
                    "install.ps1 takes -All, -NoClaudeCommands and -ClaudeCommands.")
    parser.add_argument("--all", action="store_true",
                        help="install into all agent directories even if an agent is not detected yet")
    mirrors = parser.add_mutually_exclusive_group()
    mirrors.add_argument("--no-claude-commands", action="store_true",
                         help="remove and skip legacy Claude command mirrors (default)")
    mirrors.add_argument("--claude-commands", action="store_true",
                         help="install legacy Claude command mirrors for older Claude Code versions")
    return parser.parse_args()


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    arguments = parse_arguments()
    agents = [
        ("Claude Code", has_claude_code, lambda: install_claude_code(arguments.claude_commands)),
        ("Codex CLI", has_codex,
         lambda: install_skill_copies("Codex CLI", HOME / ".codex" / "skills", CODEX_SKILLS_MANIFEST)),
        ("Antigravity", has_antigravity,
         lambda: install_skill_copies("Antigravity", HOME / ".gemini" / "config" / "skills", ANTIGRAVITY_SKILLS_MANIFEST)),
    ]
    chosen = [(name, install, arguments.all or detected()) for name, detected, install in agents]
    if not any(selected for _, _, selected in chosen):
        print("No supported agents detected (Claude Code, Codex, Antigravity). Run with --all (-All) to install anyway.")
        return 1

    save_repo_path()
    link_tools()
    normalize_origin_remote()
    for name, install, selected in chosen:
        if selected:
            install()
        else:
            print(f"Skipping {name} (not detected).")
    print("")
    print("Done. Restart your agent session to pick up new skills.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
