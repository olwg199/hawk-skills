"""Tests for install.sh against a throwaway home folder: python -m unittest discover -s tests"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALL_SH = ROOT / "install.sh"


@unittest.skipUnless(os.name != "nt" and shutil.which("bash"), "needs POSIX bash")
class InstallScriptTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def run_install(self, *args, extra_path=None):
        path = "/usr/bin:/bin" if extra_path is None else f"{extra_path}:/usr/bin:/bin"
        env = dict(os.environ, HOME=str(self.home), PATH=path)
        p = subprocess.run(["bash", str(INSTALL_SH), *args], env=env, capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def test_detects_installed_agents_and_leaves_unrelated_skills_alone(self):
        (self.home / ".claude").mkdir()
        (self.home / ".gemini" / "config" / "skills").mkdir(parents=True)
        stale = self.home / ".gemini" / "config" / "skills" / "hawk-removed-skill"
        stale.symlink_to(ROOT / "skills" / "hawk-removed-skill")
        custom = self.home / ".gemini" / "config" / "skills" / "my-other-skill"
        custom.mkdir()
        (custom / "SKILL.md").write_text("---\nname: my-other-skill\ndescription: x\n---\n", encoding="utf-8")

        code, out = self.run_install()
        self.assertEqual(code, 0, out)
        self.assertTrue((self.home / ".claude" / "skills" / "hawk-build").is_symlink())
        self.assertTrue((self.home / ".gemini" / "config" / "skills" / "hawk-build").is_symlink())
        self.assertFalse(stale.is_symlink())
        self.assertTrue((custom / "SKILL.md").is_file())

    def test_all_flag_installs_into_all_three_targets(self):
        code, out = self.run_install("--all")
        self.assertEqual(code, 0, out)
        for rel in (".claude/skills/hawk-build", ".codex/skills/hawk-build", ".gemini/config/skills/hawk-build"):
            self.assertTrue((self.home / rel).is_symlink(), rel)


if __name__ == "__main__":
    unittest.main()
