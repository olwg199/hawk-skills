#!/usr/bin/env python3
import argparse
import os
import re
import shutil
import subprocess
import sys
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


def copy_skills(target_dir: Path, manifest_path: Path, label: str = "skill: /{name}") -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    tracked = set(read_manifest(manifest_path))
    names = skill_names()
    for name in names:
        dest = target_dir / name
        if is_link(dest):
            if linked_skill_name(dest) is None:
                sys.exit(f"Refusing to replace unrelated link: {dest}")
        elif dest.exists() and (name not in tracked or not dest.is_dir()):
            sys.exit(f"Refusing to replace untracked directory: {dest}")

    remove_stale_skill_links(target_dir)
    for name in tracked:
        if not skill_exists(name):
            stale_copy = target_dir / name
            if stale_copy.is_dir() and not is_link(stale_copy):
                shutil.rmtree(stale_copy)

    for name in names:
        dest = target_dir / name
        if is_link(dest):
            remove_link(dest)
        elif dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(SKILLS_DIR / name, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        ok(label.format(name=name))

    manifest_path.write_text("".join(f"{name}\n" for name in names), encoding="utf-8")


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
