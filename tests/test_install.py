"""Tests for the installer launchers against a throwaway home folder: python -m unittest discover -s tests"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = os.name == "nt"
POWERSHELL_FLAGS = {"--all": "-All", "--claude-commands": "-ClaudeCommands"}


def is_link(path):
    if path.is_symlink():
        return True
    try:
        return bool(os.lstat(path).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except (AttributeError, OSError):
        return False


def make_directory_link(path, target):
    if WINDOWS:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(path), str(target)], capture_output=True, check=True)
    else:
        path.symlink_to(target)


@unittest.skipUnless(WINDOWS or shutil.which("bash"), "needs PowerShell on Windows or bash elsewhere")
class InstallScriptTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def run_install(self, *flags):
        python_dir = os.path.dirname(sys.executable)
        environment = {key: value for key, value in os.environ.items() if key not in ("LOCALAPPDATA", "ProgramFiles")}
        environment.update(HOME=str(self.home), USERPROFILE=str(self.home))
        if WINDOWS:
            system = os.environ["SystemRoot"]
            environment["PATH"] = os.pathsep.join([python_dir, os.path.dirname(shutil.which("git")), system,
                                                   system + "\\System32", system + "\\System32\\WindowsPowerShell\\v1.0"])
            command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "install.ps1"),
                       *[POWERSHELL_FLAGS[flag] for flag in flags]]
        else:
            environment["PATH"] = f"{python_dir}:/usr/bin:/bin"
            command = ["bash", str(ROOT / "install.sh"), *flags]
        completed = subprocess.run(command, env=environment, capture_output=True, text=True, errors="replace",
                                   timeout=180)
        return completed.returncode, completed.stdout + completed.stderr

    def test_detects_installed_agents_and_leaves_unrelated_skills_alone(self):
        (self.home / ".claude").mkdir()
        (self.home / ".gemini" / "config" / "skills").mkdir(parents=True)
        stale = self.home / ".gemini" / "config" / "skills" / "hawk-removed-skill"
        make_directory_link(stale, ROOT / "skills" / "hawk-removed-skill")
        custom = self.home / ".gemini" / "config" / "skills" / "my-other-skill"
        custom.mkdir()
        (custom / "SKILL.md").write_text("---\nname: my-other-skill\ndescription: x\n---\n", encoding="utf-8")

        code, out = self.run_install()
        self.assertEqual(code, 0, out)
        claude_skill = self.home / ".claude" / "skills" / "hawk-build"
        self.assertFalse(is_link(claude_skill))
        self.assertTrue((claude_skill / "SKILL.md").is_file())
        self.assertTrue((self.home / ".hawk-skills-claude-skills").is_file())
        ag_skill = self.home / ".gemini" / "config" / "skills" / "hawk-build"
        self.assertFalse(is_link(ag_skill))
        self.assertTrue((ag_skill / "SKILL.md").is_file())
        self.assertTrue((self.home / ".hawk-skills-antigravity-skills").is_file())
        self.assertFalse(is_link(stale) or stale.exists())
        self.assertTrue((custom / "SKILL.md").is_file())

    def test_all_flag_installs_into_all_three_targets(self):
        code, out = self.run_install("--all")
        self.assertEqual(code, 0, out)
        for rel in (".claude/skills/hawk-build", ".codex/skills/hawk-build", ".gemini/config/skills/hawk-build"):
            skill = self.home / rel
            self.assertFalse(is_link(skill), rel)
            self.assertTrue((skill / "SKILL.md").is_file(), rel)
        self.assertTrue(is_link(self.home / ".hawk-tools"))
        self.assertTrue((self.home / ".hawk-tools" / "text-edit.py").is_file())
        self.assertTrue((self.home / ".hawk-tools" / "submit-review.py").is_file())
        self.assertTrue((self.home / ".hawk-tools" / "format-question.py").is_file())
        self.assertTrue((self.home / ".hawk-tools" / "review_report.py").is_file())

    def test_command_mirrors_are_added_on_request_and_removed_by_default(self):
        commands = self.home / ".claude" / "commands"
        commands.mkdir(parents=True)
        (commands / "notes.md").write_text("mine\n", encoding="utf-8")

        code, out = self.run_install("--all", "--claude-commands")
        self.assertEqual(code, 0, out)
        self.assertTrue((commands / "hawk-build.md").is_file())
        self.assertTrue((self.home / ".hawk-skills-claude-commands").is_file())

        code, out = self.run_install("--all")
        self.assertEqual(code, 0, out)
        self.assertFalse((commands / "hawk-build.md").exists())
        self.assertFalse((self.home / ".hawk-skills-claude-commands").exists())
        self.assertTrue((commands / "notes.md").is_file())

    def test_default_install_removes_a_legacy_copied_mirror_without_a_manifest(self):
        commands = self.home / ".claude" / "commands"
        commands.mkdir(parents=True)
        (commands / "hawk-docs.md").write_text("---\nname: hawk-docs\n---\n", encoding="utf-8")
        (commands / "hawk-docs-notes.md").write_text("---\nname: hawk-docs-notes\n---\n", encoding="utf-8")

        code, out = self.run_install("--all")
        self.assertEqual(code, 0, out)
        self.assertFalse((commands / "hawk-docs.md").exists())
        self.assertTrue((commands / "hawk-docs-notes.md").is_file())

    def test_refuses_to_replace_an_untracked_real_folder(self):
        blocked = self.home / ".codex" / "skills" / "hawk-build"
        blocked.mkdir(parents=True)
        code, out = self.run_install("--all")
        self.assertNotEqual(code, 0, out)
        self.assertIn("Refusing to replace untracked directory", out)
        self.assertFalse(is_link(blocked))

    def test_antigravity_upgrades_repo_link_and_cleans_stale_tracked_copy(self):
        skills_dir = self.home / ".gemini" / "config" / "skills"
        skills_dir.mkdir(parents=True)
        make_directory_link(skills_dir / "hawk-build", ROOT / "skills" / "hawk-build")
        stale_copy = skills_dir / "hawk-removed-copy"
        stale_copy.mkdir()
        (stale_copy / "SKILL.md").write_text("---\nname: hawk-removed-copy\n---\n", encoding="utf-8")
        (self.home / ".hawk-skills-antigravity-skills").write_text("hawk-removed-copy\n", encoding="utf-8")

        code, out = self.run_install()
        self.assertEqual(code, 0, out)
        ag_skill = skills_dir / "hawk-build"
        self.assertFalse(is_link(ag_skill))
        self.assertTrue((ag_skill / "SKILL.md").is_file())
        self.assertFalse(stale_copy.exists())

    def test_antigravity_refuses_to_replace_untracked_directory(self):
        blocked = self.home / ".gemini" / "config" / "skills" / "hawk-build"
        blocked.mkdir(parents=True)
        code, out = self.run_install("--all")
        self.assertNotEqual(code, 0, out)
        self.assertIn("Refusing to replace untracked directory", out)

    def test_antigravity_refuses_to_replace_unrelated_link(self):
        other = self.home / "elsewhere" / "hawk-build"
        other.mkdir(parents=True)
        skills_dir = self.home / ".gemini" / "config" / "skills"
        skills_dir.mkdir(parents=True)
        make_directory_link(skills_dir / "hawk-build", other)
        code, out = self.run_install("--all")
        self.assertNotEqual(code, 0, out)
        self.assertIn("Refusing to replace unrelated link", out)


if __name__ == "__main__":
    unittest.main()
