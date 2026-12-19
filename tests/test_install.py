"""Tests for the installer launchers against a throwaway home folder: python -m unittest discover -s tests"""
import io
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import install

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

    def test_antigravity_upgrades_repo_link_and_preserves_unknown_stale_copy(self):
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
        self.assertTrue((stale_copy / "SKILL.md").is_file())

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


class SkillCopyTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "source"
        self.target = self.root / "skills"
        self.manifest = self.root / "manifest"
        self.skill = self.target / "hawk-one"
        for name in ("hawk-one", "hawk-two"):
            folder = self.source / name
            folder.mkdir(parents=True)
            (folder / "SKILL.md").write_bytes(b"original")
        sources = patch.object(install, "SKILLS_DIR", self.source)
        sources.start()
        self.addCleanup(sources.stop)

    def update(self):
        with redirect_stdout(io.StringIO()):
            install.copy_skills(self.target, self.manifest)

    def test_invalid_manifest_cannot_delete_skills_or_siblings(self):
        self.update()
        other = self.target / "other"
        sibling = self.root / "hawk-outside"
        other.mkdir()
        sibling.mkdir()
        for entry in (".", "../hawk-outside", str(sibling), "other", "hawk-one/../other"):
            with self.subTest(entry=entry):
                self.manifest.write_text("hawk-one\nhawk-two\n" + entry + "\n", encoding="utf-8")
                with self.assertRaises(SystemExit):
                    self.update()
                self.assertTrue(other.is_dir())
                self.assertTrue(sibling.is_dir())

    def test_same_name_replacement_survives_update_and_cleanup(self):
        self.update()
        self.skill.rename(self.root / "saved")
        self.skill.mkdir()
        personal = self.skill / "SKILL.md"
        personal.write_bytes(b"mine")
        with self.assertRaises(SystemExit):
            self.update()
        self.assertEqual(personal.read_bytes(), b"mine")
        shutil.rmtree(self.source / "hawk-one")
        self.update()
        self.assertEqual(personal.read_bytes(), b"mine")

    def test_local_additions_to_a_marked_copy_are_preserved(self):
        self.update()
        personal = self.skill / "notes"
        personal.write_bytes(b"mine")
        with self.assertRaises(SystemExit):
            self.update()
        self.assertEqual(personal.read_bytes(), b"mine")

    def test_modified_file_in_a_stale_copy_survives_cleanup(self):
        self.update()
        personal = self.skill / "SKILL.md"
        personal.write_bytes(b"personal")
        shutil.rmtree(self.source / "hawk-one")
        self.update()
        self.assertEqual(personal.read_bytes(), b"personal")

    def test_stale_copy_with_personal_link_does_not_block_other_updates(self):
        self.update()
        personal = self.root / "personal"
        personal.mkdir()
        (personal / "notes").write_bytes(b"mine")
        link = self.skill / "personal"
        make_directory_link(link, personal)
        shutil.rmtree(self.source / "hawk-one")
        (self.source / "hawk-two" / "SKILL.md").write_bytes(b"updated")

        self.update()

        self.assertTrue(is_link(link))
        self.assertTrue(link.samefile(personal))
        self.assertEqual((personal / "notes").read_bytes(), b"mine")
        self.assertEqual((self.skill / "SKILL.md").read_bytes(), b"original")
        self.assertEqual((self.target / "hawk-two" / "SKILL.md").read_bytes(), b"updated")

    def test_matching_untracked_copy_is_not_adopted(self):
        shutil.copytree(self.source / "hawk-one", self.skill)
        with self.assertRaises(SystemExit):
            self.update()
        self.assertFalse(self.manifest.exists())

    def test_matching_legacy_copy_is_updated_then_removed_when_obsolete(self):
        shutil.copytree(self.source / "hawk-one", self.skill)
        self.manifest.write_bytes(b"hawk-one\n")
        self.update()
        (self.source / "hawk-one" / "SKILL.md").write_bytes(b"new")
        self.update()
        self.assertEqual((self.skill / "SKILL.md").read_bytes(), b"new")
        shutil.rmtree(self.source / "hawk-one")
        self.update()
        self.assertFalse(self.skill.exists())

    def test_retry_after_second_copy_fails(self):
        copytree = shutil.copytree

        def interrupted_copy(source, destination, **options):
            copytree(source, destination, **options)
            if Path(source).name == "hawk-two":
                raise OSError("interrupted")

        with patch.object(shutil, "copytree", interrupted_copy), self.assertRaises(OSError):
            self.update()
        self.update()
        for name in ("hawk-one", "hawk-two"):
            self.assertEqual((self.target / name / "SKILL.md").read_bytes(), b"original")

    def test_retry_with_different_skills_removes_only_unchanged_unlisted_copies(self):
        replace = Path.replace

        def interrupt_manifest_write(path, destination):
            if destination == self.manifest:
                raise OSError("interrupted")
            return replace(path, destination)

        with patch.object(Path, "replace", interrupt_manifest_write), self.assertRaises(OSError):
            self.update()
        self.assertFalse(self.manifest.exists())
        self.assertEqual((self.skill / "SKILL.md").read_bytes(), b"original")
        personal = self.target / "hawk-two" / "SKILL.md"
        self.assertEqual(personal.read_bytes(), b"original")
        personal.write_bytes(b"mine")
        (self.source / "hawk-one").rename(self.source / "hawk-three")
        shutil.rmtree(self.source / "hawk-two")

        self.update()

        self.assertFalse(self.skill.exists())
        self.assertEqual(personal.read_bytes(), b"mine")
        self.assertEqual((self.target / "hawk-three" / "SKILL.md").read_bytes(), b"original")

    def test_failed_swap_restores_previous_copy(self):
        self.update()
        (self.source / "hawk-one" / "SKILL.md").write_bytes(b"updated")
        rename = Path.rename

        def fail_publication(path, destination):
            if destination == self.skill and path.name == "hawk-one":
                raise OSError("cannot publish")
            return rename(path, destination)

        with patch.object(Path, "rename", fail_publication), self.assertRaises(OSError):
            self.update()
        self.assertEqual((self.skill / "SKILL.md").read_bytes(), b"original")
        self.update()
        self.assertEqual((self.skill / "SKILL.md").read_bytes(), b"updated")


if __name__ == "__main__":
    unittest.main()
