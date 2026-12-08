"""Linter tests for hawk-skills metadata, links, sizing, and sync: python3 -m unittest discover -s tests"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / "skills"
ALLOWED_FRONTMATTER_KEYS = {"name", "description", "license", "allowed-tools", "metadata"}
MAX_SKILL_MD_LINES = 200
LINK_RE = re.compile(r"\[[^\]]+\]\(([^)\s]+)\)")
FENCED_BLOCK_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`]+`")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise AssertionError("SKILL.md must start with YAML frontmatter '---'")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        raise AssertionError("SKILL.md frontmatter is missing closing '---'")
    data: dict[str, str] = {}
    current_key = None
    for line in lines[1:end]:
        if re.match(r"^[a-zA-Z0-9_-]+:", line):
            key, _, val = line.partition(":")
            current_key = key.strip()
            data[current_key] = val.strip()
        elif current_key is not None and line.startswith((" ", "\t")):
            data[current_key] = (data[current_key] + " " + line.strip()).strip()
    return data, "\n".join(lines[end + 1 :])


class SkillsLintTest(unittest.TestCase):
    def skill_dirs(self) -> list[Path]:
        return sorted(p.parent for p in SKILLS_DIR.glob("*/SKILL.md"))

    def test_sync_agent_instructions_has_no_drift(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "sync-agent-instructions.py"), "--check"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_frontmatter_naming_and_line_budget(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for skill_dir in self.skill_dirs():
            with self.subTest(skill=skill_dir.name):
                self.assertTrue(skill_dir.name.startswith("hawk-"), f"{skill_dir.name} must start with hawk-")
                self.assertFalse((skill_dir / "README.md").exists(), f"{skill_dir.name} must not contain README.md")
                self.assertTrue((ROOT / "docs" / "skills" / f"{skill_dir.name}.md").is_file())
                self.assertIn(f"[{skill_dir.name}](docs/skills/{skill_dir.name}.md)", readme)

                text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
                line_count = len(text.splitlines())
                self.assertLessEqual(
                    line_count,
                    MAX_SKILL_MD_LINES,
                    f"{skill_dir.name}/SKILL.md has {line_count} lines (limit {MAX_SKILL_MD_LINES})",
                )
                fm, body = parse_frontmatter(text)
                extra = set(fm) - ALLOWED_FRONTMATTER_KEYS
                self.assertFalse(extra, f"Unsupported frontmatter keys in {skill_dir.name}: {sorted(extra)}")
                self.assertEqual(fm.get("name"), skill_dir.name)
                self.assertTrue(fm.get("description"))
                self.assertIn("Invocation text: $ARGUMENTS", body)

    def test_openai_yaml_matches_explicit_invocation(self):
        for skill_dir in self.skill_dirs():
            with self.subTest(skill=skill_dir.name):
                openai_yaml = skill_dir / "agents" / "openai.yaml"
                self.assertTrue(openai_yaml.is_file(), f"Missing {openai_yaml}")
                yaml_text = openai_yaml.read_text(encoding="utf-8")
                fm, _ = parse_frontmatter((skill_dir / "SKILL.md").read_text(encoding="utf-8"))
                desc = fm.get("description", "").lower()
                if "use only when the user" in desc:
                    self.assertIn(
                        "allow_implicit_invocation: false",
                        yaml_text,
                        f"{skill_dir.name} is explicit-only in description but lacks allow_implicit_invocation: false",
                    )

    def test_relative_links_in_skill_markdown_resolve(self):
        for skill_dir in self.skill_dirs():
            for md_file in sorted(skill_dir.rglob("*.md")):
                text = md_file.read_text(encoding="utf-8")
                prose = INLINE_CODE_RE.sub("", FENCED_BLOCK_RE.sub("", text))
                for target in LINK_RE.findall(prose):
                    if target.startswith(("http://", "https://", "mailto:", "#")):
                        continue
                    rel_path = target.split("#", 1)[0]
                    resolved = (md_file.parent / rel_path).resolve()
                    with self.subTest(file=str(md_file.relative_to(ROOT)), link=target):
                        self.assertTrue(resolved.exists(), f"Broken link {target} in {md_file.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
