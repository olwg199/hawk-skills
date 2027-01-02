"""Tests for environment.py, run against a throwaway home folder: python -m unittest discover -s tests"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ENV = Path(__file__).resolve().parents[2] / "environment"
SCRIPT = ENV / "environment.py"


def is_link(path):
    return path.is_symlink() or (hasattr(os.path, "isjunction") and os.path.isjunction(path))


def make_link(link, target):
    link.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
    else:
        link.symlink_to(target, target_is_directory=True)


class EnvironmentTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                        GIT_CONFIG_GLOBAL=str(self.home / ".gitconfig"))

    def tearDown(self):
        # A linked hooks folder must be removed as a link, never followed.
        path = self.home / ".githooks"
        if is_link(path):
            os.rmdir(path) if os.name == "nt" else os.unlink(path)
        shutil.rmtree(self.home, ignore_errors=True)

    def run_env(self, *args):
        p = subprocess.run([sys.executable, str(SCRIPT), *args], env=self.env, capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def path(self, rel):
        return self.home / rel

    def settings(self):
        return json.loads(self.path(".claude/settings.json").read_text(encoding="utf-8"))

    def agy_hooks(self):
        return json.loads(self.path(".gemini/config/hooks.json").read_text(encoding="utf-8"))

    def claude_hook(self, script):
        entries = [e for e in self.settings()["hooks"]["PreToolUse"] if script in e["hooks"][0]["command"]]
        self.assertEqual(len(entries), 1, entries)
        return entries[0]["matcher"], entries[0]["hooks"][0]["command"]

    def backups(self, name):
        return list((self.home / ".hawk-environment-backups").rglob(name))

    def test_fresh_apply_then_check_is_clean(self):
        code, out = self.run_env("apply")
        self.assertEqual(code, 0, out)
        for rel in (
            ".claude/CLAUDE.md",
            ".codex/AGENTS.md",
            ".gemini/config/AGENTS.md",
            ".claude/hooks/hawk/no_ai_in_pr.py",
            ".claude/hooks/hawk/no_secret_output.py",
            ".gemini/config/hooks/hawk/no_ai_in_pr.py",
            ".gemini/config/hooks/hawk/no_secret_output.py",
            ".gemini/config/hooks.json",
            ".githooks/commit-msg",
        ):
            self.assertTrue(self.path(rel).is_file(), rel)
        self.assertIn((ENV / "rules.md").read_text(encoding="utf-8").strip()[:40],
                      self.path(".claude/CLAUDE.md").read_text(encoding="utf-8"))
        self.assertIn("ask_question", self.path(".gemini/config/AGENTS.md").read_text(encoding="utf-8"))
        code, out = self.run_env("check")
        self.assertEqual(code, 0, out)
        self.assertNotIn("CHANGED", out)
        self.assertNotIn("  missing ", out)

    def test_roles_are_installed_only_for_their_host_and_preserve_local_settings(self):
        config = self.path(".codex/config.toml")
        config.parent.mkdir()
        local_config = b'model = "local-model"\nmodel_reasoning_effort = "low"\n'
        config.write_bytes(local_config)
        code, out = self.run_env("apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(config.read_bytes(), local_config)
        for host, role in (("codex", "terra_helper.toml"), ("codex", "astra_advisor.toml"),
                           ("claude", "hawk-sonnet-helper.md"), ("claude", "hawk-fable-advisor.md")):
            target = self.path(f".{host}/agents") / role
            self.assertEqual(target.read_bytes(), (ENV / host / "agents" / role).read_bytes())
            self.assertFalse(is_link(target))
            self.assertEqual(list(self.home.rglob(role)), [target])

    def auto_review_fixture(self):
        catalog = self.path("catalog.json")
        if os.name == "nt":
            self.path("codex.cmd").write_bytes(b'@type "%~dp0catalog.json"\r\n')
        else:
            cli = self.path("codex")
            cli.write_bytes(b'#!/bin/sh\n[ "$*" = "debug models --bundled" ] || exit 2\ncat catalog.json\n')
            cli.chmod(0o700)
        self.env["PATH"] = str(self.home) + os.pathsep + self.env["PATH"]
        config = self.path(".codex/config.toml")
        config.parent.mkdir()
        extra = (ENV / "codex/auto-review.md").read_text(encoding="utf-8").strip()

        def set_base(base):
            model = {"slug": "codex-auto-review", "model_messages": {"auto_review": {"policy": base}}}
            catalog.write_text(json.dumps({"models": [model]}), encoding="utf-8")

        def settings(base):
            return (f"model = 'local'\n[auto_review]\npolicy = '''\n{base}\n\n{extra}\n'''\n"
                    "[other]\nkeep = true # preserved\n").encode()

        set_base("original")
        config.write_bytes(settings("original"))
        return config, set_base, settings

    @unittest.skipUnless(sys.version_info >= (3, 11), "TOML support")
    def test_auto_review_check_and_apply_preserve_other_settings(self):
        config, set_base, settings = self.auto_review_fixture()
        self.assertEqual(self.run_env("apply")[0], 0)
        state = self.path(".hawk-environment-state.json")
        previous = state.read_bytes()
        for base in ("updated", "updated again"):
            original = config.read_bytes()
            set_base(base)
            code, out = self.run_env("check")
            self.assertEqual(code, 0, out)
            self.assertIn("outdated   Codex auto_review.policy", out)
            self.assertEqual(config.read_bytes(), original)
            self.assertEqual(state.read_bytes(), previous)
            for _ in range(2):
                code, out = self.run_env("apply")
                self.assertEqual(code, 0, out)
                self.assertEqual(config.read_bytes(), settings(base))
            previous = state.read_bytes()

    @unittest.skipUnless(sys.version_info >= (3, 11), "TOML support")
    def test_auto_review_preserves_crlf(self):
        config, set_base, settings = self.auto_review_fixture()
        config.write_bytes(settings("original").replace(b"\n", b"\r\n"))
        self.assertEqual(self.run_env("apply")[0], 0)
        set_base("updated")
        self.assertEqual(self.run_env("apply")[0], 0)
        self.assertEqual(config.read_bytes(), settings("updated").replace(b"\n", b"\r\n"))

    @unittest.skipUnless(sys.version_info >= (3, 11), "TOML support")
    def test_auto_review_keeps_manual_changes_even_with_replace(self):
        config, set_base, settings = self.auto_review_fixture()
        self.assertEqual(self.run_env("apply")[0], 0)
        set_base("updated")
        edited = settings("local edit")
        config.write_bytes(edited)
        code, out = self.run_env("apply", "--replace")
        self.assertEqual(code, 1, out)
        self.assertIn("custom or edited policy", out)
        self.assertNotIn("local edit", out)
        self.assertEqual(config.read_bytes(), edited)

    @unittest.skipUnless(sys.version_info >= (3, 11), "TOML support")
    def test_auto_review_keeps_config_when_base_is_unavailable(self):
        config, set_base, settings = self.auto_review_fixture()
        self.assertEqual(self.run_env("apply")[0], 0)
        for base in (None, " ", "invalid ''' delimiter", "## Social media publishing"):
            set_base(base)
            code, out = self.run_env("apply")
            self.assertEqual(code, 1, out)
            self.assertIn("SETTINGS   Codex auto_review.policy", out)
            self.assertEqual(config.read_bytes(), settings("original"))

    def test_apply_preserves_edited_and_unrelated_roles(self):
        code, out = self.run_env("apply")
        self.assertEqual(code, 0, out)
        edited = self.path(".codex/agents/terra_helper.toml")
        unrelated = self.path(".codex/agents/local.toml")
        edited.write_bytes(b'name = "edited"\n')
        unrelated.write_bytes(b'name = "local"\n')
        helper = self.path(".claude/agents/hawk-sonnet-helper.md")
        reviewer = self.path(".claude/agents/code-reviewer.md")
        helper.write_bytes(b"custom helper\n")
        reviewer.write_bytes(b"personal reviewer\n")
        code, out = self.run_env("apply")
        self.assertEqual(code, 1, out)
        self.assertIn("CHANGED    ~/.codex/agents/terra_helper.toml", out)
        self.assertEqual(edited.read_bytes(), b'name = "edited"\n')
        self.assertEqual(unrelated.read_bytes(), b'name = "local"\n')
        self.assertIn("CHANGED    ~/.claude/agents/hawk-sonnet-helper.md", out)
        self.assertEqual(helper.read_bytes(), b"custom helper\n")
        self.assertEqual(reviewer.read_bytes(), b"personal reviewer\n")

    def test_local_rules_are_appended_and_updated(self):
        local = self.path(".hawk-environment/local/claude.md")
        local.parent.mkdir(parents=True)
        local.write_text("- local rule one\n", encoding="utf-8")
        self.run_env("apply")
        self.assertIn("local rule one", self.path(".claude/CLAUDE.md").read_text(encoding="utf-8"))
        local.write_text("- local rule two\n", encoding="utf-8")
        code, out = self.run_env("check")
        self.assertIn("outdated", out)
        self.assertNotIn("CHANGED", out)
        code, out = self.run_env("apply")
        self.assertEqual(code, 0, out)
        self.assertIn("local rule two", self.path(".claude/CLAUDE.md").read_text(encoding="utf-8"))

    def test_local_rules_with_a_byte_order_mark_or_in_utf16(self):
        local = self.path(".hawk-environment/local/claude.md")
        local.parent.mkdir(parents=True)
        local.write_bytes(b"\xef\xbb\xbf- local rule\n")
        code, out = self.run_env("apply")
        self.assertEqual(code, 0, out)
        text = self.path(".claude/CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("- local rule", text)
        self.assertNotIn("﻿", text)
        local.write_bytes("- other rule\n".encode("utf-16"))
        before = self.path(".claude/CLAUDE.md").read_bytes()
        code, out = self.run_env("apply")
        self.assertEqual(code, 1, out)
        self.assertIn("is not UTF-8 text", out)
        self.assertNotIn("Traceback", out)
        self.assertEqual(self.path(".claude/CLAUDE.md").read_bytes(), before)

    def test_common_local_rules_apply_to_all_agents_before_agent_local_rules(self):
        local_dir = self.path(".hawk-environment/local")
        tools = local_dir / "tools"
        tools.mkdir(parents=True)
        (tools / "shared-tool.md").write_text("# Shared tool\n", encoding="utf-8")
        (local_dir / "common.md").write_text("- common local rule `{tools}/shared-tool.md`\n", encoding="utf-8")
        (local_dir / "claude.md").write_text("- claude-only local rule\n", encoding="utf-8")
        code, out = self.run_env("apply")
        self.assertEqual(code, 0, out)
        self.assertNotIn("no local rules for", out)
        for rules, folder in ((".claude/CLAUDE.md", ".claude/hawk-tools"), (".codex/AGENTS.md", ".codex/hawk-tools"),
                              (".gemini/config/AGENTS.md", ".hawk-environment/hawk-tools")):
            text = self.path(rules).read_text(encoding="utf-8")
            self.assertIn(f"`~/{folder}/shared-tool.md`", text)
        claude_text = self.path(".claude/CLAUDE.md").read_text(encoding="utf-8")
        self.assertLess(claude_text.index("common local rule"), claude_text.index("claude-only local rule"))
        self.assertNotIn("claude-only local rule", self.path(".gemini/config/AGENTS.md").read_text(encoding="utf-8"))

    def test_tool_instructions_are_copied_to_every_agent_and_linked_from_its_rules(self):
        tools = self.path(".hawk-environment/local/tools")
        tools.mkdir(parents=True)
        (tools / "my-tool.md").write_text("# My tool\n", encoding="utf-8")
        self.path(".hawk-environment/local/codex.md").write_text("- **My tool:** `{tools}/my-tool.md`.\n",
                                                                 encoding="utf-8")
        code, out = self.run_env("apply")
        self.assertEqual(code, 0, out)
        for rules, folder in ((".claude/CLAUDE.md", ".claude/hawk-tools"), (".codex/AGENTS.md", ".codex/hawk-tools"),
                              (".gemini/config/AGENTS.md", ".hawk-environment/hawk-tools")):
            for name in ("simulators.md", "my-tool.md"):
                self.assertTrue(self.path(f"{folder}/{name}").is_file(), f"{folder}/{name}")
            text = self.path(rules).read_text(encoding="utf-8")
            self.assertIn(f"`~/{folder}/simulators.md`", text)
            self.assertNotIn("{tools}", text)
            self.assertNotIn("Packaged from", self.path(f"{folder}/code-clarity.md").read_text(encoding="utf-8"))
        self.assertIn("`~/.codex/hawk-tools/my-tool.md`", self.path(".codex/AGENTS.md").read_text(encoding="utf-8"))

    def test_tool_name_clash_and_missing_tool_file_are_problems(self):
        tools = self.path(".hawk-environment/local/tools")
        tools.mkdir(parents=True)
        (tools / "simulators.md").write_text("# Mine\n", encoding="utf-8")
        self.path(".hawk-environment/local/claude.md").write_text("- `{tools}/gone.md`\n", encoding="utf-8")
        code, out = self.run_env("apply")
        self.assertEqual(code, 1, out)
        self.assertIn("CLASH      ~/.hawk-environment/local/tools/simulators.md", out)
        self.assertIn("MISSING    {tools}/gone.md", out)
        self.assertEqual(self.path(".claude/hawk-tools/simulators.md").read_bytes(),
                         (ENV / "tools" / "simulators.md").read_bytes())

    def test_home_edit_is_kept_until_replace_and_then_backed_up(self):
        self.run_env("apply")
        rules = self.path(".claude/CLAUDE.md")
        rules.write_text(rules.read_text(encoding="utf-8") + "- home edit\n", encoding="utf-8")
        code, out = self.run_env("check")
        self.assertEqual(code, 1, out)
        self.assertIn("CHANGED    ~/.claude/CLAUDE.md", out)
        code, out = self.run_env("apply")
        self.assertEqual(code, 1, out)
        self.assertIn("home edit", rules.read_text(encoding="utf-8"))
        code, out = self.run_env("apply", "--replace")
        self.assertEqual(code, 0, out)
        self.assertNotIn("home edit", rules.read_text(encoding="utf-8"))
        self.assertIn("home edit", self.backups("CLAUDE.md")[0].read_text(encoding="utf-8"))

    def test_files_not_written_by_the_script_are_changed_and_others_untouched(self):
        self.path(".codex").mkdir()
        self.path(".codex/AGENTS.md").write_text("my own codex rules\n", encoding="utf-8")
        self.path(".githooks").mkdir()
        self.path(".githooks/commit-msg").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        self.path(".claude/hooks").mkdir(parents=True)
        self.path(".claude/hooks/mine.py").write_text("print(1)\n", encoding="utf-8")
        code, out = self.run_env("check")
        self.assertEqual(code, 1, out)
        self.assertIn("CHANGED    ~/.codex/AGENTS.md", out)
        self.assertIn("CHANGED    ~/.githooks/commit-msg", out)
        code, out = self.run_env("apply", "--replace")
        self.assertEqual(code, 0, out)
        self.assertTrue(self.backups("AGENTS.md") and self.backups("commit-msg"))
        self.assertEqual(self.path(".claude/hooks/mine.py").read_text(encoding="utf-8"), "print(1)\n")

    def test_files_dropped_from_environment_are_removed(self):
        self.run_env("apply")
        stale = self.path(".githooks/old-hook")
        stale.write_bytes(b"#!/bin/sh\n")
        state_path = self.path(".hawk-environment-state.json")
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["files"][".githooks/old-hook"] = hashlib.sha256(b"#!/bin/sh\n").hexdigest()
        state_path.write_text(json.dumps(state), encoding="utf-8")
        code, out = self.run_env("apply")
        self.assertEqual(code, 0, out)
        self.assertFalse(stale.exists())

    def test_settings_keep_user_hooks_and_are_backed_up(self):
        user = {"theme": "dark", "hooks": {"PreToolUse": [{"matcher": "Bash|PowerShell", "hooks": [
            {"type": "command", "command": "echo a"},
            {"type": "command", "command": "old-python -I -c x old/.claude/hooks/hawk/no_ai_in_pr.py"}]}]}}
        self.path(".claude").mkdir()
        # Windows PowerShell 5.1 writes UTF-8 with a byte order mark.
        self.path(".claude/settings.json").write_bytes(b"\xef\xbb\xbf" + json.dumps(user).encode("utf-8"))
        code, out = self.run_env("apply")
        self.assertEqual(code, 0, out)
        text = json.dumps(self.settings())
        self.assertIn("echo a", text)
        self.assertNotIn("old-python", text)
        self.assertEqual(text.count("no_ai_in_pr.py"), 1)
        self.assertEqual(self.settings()["theme"], "dark")
        self.assertEqual(self.settings()["attribution"], {"commit": "", "pr": ""})
        self.assertTrue(self.backups("settings.json"))
        code, out = self.run_env("apply")
        self.assertIn("settings.json already has", out)

    def test_codex_rewrites_bom_with_backup_and_keeps_hook_order(self):
        self.assertEqual(self.run_env("apply")[0], 0)
        path = self.path(".codex/hooks.json")
        data = json.loads(path.read_text(encoding="utf-8"))
        groups = data["hooks"]["PreToolUse"]
        self.assertEqual(len(groups[0]["hooks"]), 2)
        groups.append({"matcher": "^Bash$", "hooks": [{"type": "command", "command": "echo personal"}]})
        original = json.dumps(data).encode("utf-8-sig")
        path.write_bytes(original)
        self.assertIn(".codex/hooks.json needs", self.run_env("check")[1])
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(self.run_env("apply")[0], 0)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), data)
        self.assertIn(original, [backup.read_bytes() for backup in self.backups("hooks.json")])
        self.assertEqual(self.run_env("apply")[0], 0)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), data)

    def test_codex_custom_hook_is_reported_without_replacement_or_duplication(self):
        self.assertEqual(self.run_env("apply")[0], 0)
        path = self.path(".codex/hooks.json")
        data = json.loads(path.read_text(encoding="utf-8"))
        action = data["hooks"]["PreToolUse"][0]["hooks"][0]
        original = action["command"]
        changes = [{"async": True}, {"command": original + " 2>> hook.log"}, {"command": "audit && " + original}]
        if os.name == "nt":
            changes.extend([{"commandWindows": "echo custom"}, {"command_windows": "echo custom"}])
        for change in changes:
            with self.subTest(fields=list(change)):
                action.clear()
                action.update({"type": "command", "command": original})
                action.update(change)
                path.write_text(json.dumps(data), encoding="utf-8")
                for mode in ("check", "apply"):
                    code, out = self.run_env(mode)
                    self.assertEqual(code, 1, out)
                    self.assertIn("SETTINGS   ~/.codex/hooks.json", out)
                    self.assertEqual(json.loads(path.read_text(encoding="utf-8")), data)

    def test_invalid_settings_are_a_problem_and_left_alone(self):
        self.path(".claude").mkdir()
        self.path(".claude/settings.json").write_text("{not json", encoding="utf-8")
        self.path(".gemini/config").mkdir(parents=True)
        self.path(".gemini/config/hooks.json").write_text("[]", encoding="utf-8")
        code, out = self.run_env("apply")
        self.assertEqual(code, 1, out)
        self.assertIn("SETTINGS   ~/.claude/settings.json", out)
        self.assertIn("SETTINGS   ~/.gemini/config/hooks.json", out)
        self.assertEqual(self.path(".claude/settings.json").read_text(encoding="utf-8"), "{not json")
        self.assertEqual(self.path(".gemini/config/hooks.json").read_text(encoding="utf-8"), "[]")

    def test_antigravity_hooks_keep_user_hooks_and_block_or_allow(self):
        user = {"lint-checker": {"PostToolUse": [{"matcher": "run_command", "hooks": [{"command": "echo lint"}]}]}}
        self.path(".gemini/config").mkdir(parents=True)
        self.path(".gemini/config/hooks.json").write_text(json.dumps(user), encoding="utf-8")
        code, out = self.run_env("apply")
        self.assertEqual(code, 0, out)
        self.assertIn("lint-checker", self.agy_hooks())
        self.assertTrue(self.backups("hooks.json"))
        command = self.agy_hooks()["hawk-no-ai-in-pr"]["PreToolUse"][0]["hooks"][0]["command"]
        blocked_stdin = json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": 'gh pr create --title "Made with Antigravity"'}}})
        clean_stdin = json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": 'gh pr create --title "Fix installer"'}}})
        blocked = subprocess.run(command, shell=True, input=blocked_stdin, capture_output=True, text=True)
        self.assertEqual(blocked.returncode, 0)
        self.assertEqual(json.loads(blocked.stdout)["decision"], "deny")
        clean = subprocess.run(command, shell=True, input=clean_stdin, capture_output=True, text=True)
        self.assertEqual(clean.returncode, 0)
        self.assertEqual(json.loads(clean.stdout), {"decision": "allow"})
        script = self.path(".gemini/config/hooks/hawk/no_ai_in_pr.py")
        script.rename(script.with_suffix(".bak"))
        try:
            missing = subprocess.run(command, shell=True, input=blocked_stdin, capture_output=True, text=True)
            self.assertEqual(missing.returncode, 0)
            self.assertEqual(json.loads(missing.stdout), {"decision": "allow"})
        finally:
            script.with_suffix(".bak").rename(script)

    def test_registered_hook_blocks_ai_pr_text_and_passes_when_script_is_missing(self):
        self.run_env("apply")
        _, command = self.claude_hook("no_ai_in_pr.py")
        stdin = json.dumps({"tool_input": {"command": 'gh pr create --title "Made by Claude"'}})
        shells = [None] + ([shutil.which("sh")] if os.name == "nt" and shutil.which("sh") else [])
        for shell in shells:
            def run():
                args = [shell, "-c", command] if shell else command
                return subprocess.run(args, shell=shell is None, input=stdin, capture_output=True, text=True).returncode
            with self.subTest(shell=shell or "default"):
                self.assertEqual(run(), 2)
                script = self.path(".claude/hooks/hawk/no_ai_in_pr.py")
                script.rename(script.with_suffix(".bak"))
                try:
                    self.assertEqual(run(), 0)
                finally:
                    script.with_suffix(".bak").rename(script)

    def test_secret_hook_is_registered_once_for_shell_and_read_in_claude(self):
        self.run_env("apply")
        code, out = self.run_env("apply")
        self.assertEqual(code, 0, out)
        self.assertIn("settings.json already has", out)
        matcher, command = self.claude_hook("no_secret_output.py")
        self.assertEqual(set(matcher.split("|")), {"Bash", "PowerShell", "Read"})
        for tool_input, blocked in (({"command": "cat .env"}, True), ({"file_path": "/app/.env"}, True),
                                    ({"command": "cat README.md"}, False), ({"file_path": "/app/.env.example"}, False)):
            with self.subTest(tool_input=tool_input):
                result = subprocess.run(command, shell=True, input=json.dumps({"tool_input": tool_input}),
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 2 if blocked else 0, result.stderr)

    def test_line_ending_guard_runs_after_edit_tools_in_claude(self):
        self.run_env("apply")
        entries = [e for e in self.settings()["hooks"]["PostToolUse"] if "eol_guard.py" in e["hooks"][0]["command"]]
        self.assertEqual(len(entries), 1, entries)
        self.assertEqual(set(entries[0]["matcher"].split("|")), {"Edit", "Write", "MultiEdit", "NotebookEdit"})

    def test_secret_hook_is_registered_for_antigravity_shell_and_file_reads(self):
        self.run_env("apply")
        code, out = self.run_env("apply")
        self.assertIn("hooks.json already has", out)
        groups = self.agy_hooks()["hawk-no-secret-output"]["PreToolUse"]
        self.assertEqual({g["matcher"] for g in groups}, {"run_command", "view_file", "read_file"})
        calls = {"run_command": {"CommandLine": "printenv"}, "view_file": {"AbsolutePath": "/app/AuthKey.p8"},
                 "read_file": {"Path": "/app/secrets.json"}}
        for group in groups:
            with self.subTest(tool=group["matcher"]):
                stdin = json.dumps({"toolCall": {"name": group["matcher"], "args": calls[group["matcher"]]}})
                command = group["hooks"][0]["command"]
                result = subprocess.run(command, shell=True, input=stdin, capture_output=True, text=True)
                self.assertEqual(json.loads(result.stdout)["decision"], "deny", result.stderr)

    def test_autocrlf_is_set_and_another_value_needs_replace(self):
        code, out = self.run_env("apply")
        self.assertEqual(code, 0, out)
        get = lambda: subprocess.run(["git", "config", "--global", "--get", "core.autocrlf"], env=self.env,
                                     capture_output=True, text=True).stdout.strip()
        self.assertEqual(get(), "input")
        subprocess.run(["git", "config", "--global", "core.autocrlf", "true"], env=self.env, check=True)
        code, out = self.run_env("check")
        self.assertEqual(code, 1, out)
        self.assertIn("CHANGED    git core.autocrlf is true", out)
        code, out = self.run_env("apply", "--replace", "core.autocrlf")
        self.assertEqual(code, 0, out)
        self.assertEqual(get(), "input")
        state = json.loads(self.path(".hawk-environment-state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["previous core.autocrlf"], "true")

    def test_other_git_hooks_path_needs_replace_and_is_saved(self):
        subprocess.run(["git", "config", "--global", "core.hooksPath", "/other/hooks"], env=self.env, check=True)
        code, out = self.run_env("check")
        self.assertEqual(code, 1, out)
        self.assertIn("CHANGED    git core.hooksPath", out)
        code, out = self.run_env("apply", "--replace")
        self.assertEqual(code, 0, out)
        state = json.loads(self.path(".hawk-environment-state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["previous core.hooksPath"], "/other/hooks")

    def test_nothing_is_written_through_a_linked_hooks_folder_until_replace_names_it(self):
        dotfiles = self.path("dotfiles/githooks")
        dotfiles.mkdir(parents=True)
        (dotfiles / "pre-commit").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        make_link(self.path(".githooks"), dotfiles)
        code, out = self.run_env("apply")
        self.assertEqual(code, 1, out)
        self.assertIn("CHANGED    ~/.githooks is a link", out)
        self.assertEqual([p.name for p in dotfiles.iterdir()], ["pre-commit"])
        self.assertTrue(self.path(".claude/hooks/hawk/no_ai_in_pr.py").is_file())
        code, out = self.run_env("apply", "--replace", "~/.githooks")
        self.assertEqual(code, 0, out)
        self.assertFalse(is_link(self.path(".githooks")))
        self.assertTrue(self.path(".githooks/commit-msg").is_file())
        self.assertEqual([p.name for p in dotfiles.iterdir()], ["pre-commit"])

    def test_replace_takes_only_the_named_items(self):
        for rel, text in ((".claude/CLAUDE.md", "my claude rules\n"), (".codex/AGENTS.md", "my codex rules\n")):
            self.path(rel).parent.mkdir(parents=True, exist_ok=True)
            self.path(rel).write_text(text, encoding="utf-8")
        code, out = self.run_env("apply", "--replace", "~/.codex/AGENTS.md")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.path(".claude/CLAUDE.md").read_text(encoding="utf-8"), "my claude rules\n")
        self.assertNotEqual(self.path(".codex/AGENTS.md").read_text(encoding="utf-8"), "my codex rules\n")
        self.assertTrue(self.backups("AGENTS.md"))
        self.assertFalse(self.backups("CLAUDE.md"))
        code, out = self.run_env("apply", "--replace", "~/.claude/CLAUDE.mdx")
        self.assertEqual(code, 1, out)
        self.assertIn("UNKNOWN    --replace ~/.claude/CLAUDE.mdx", out)


if __name__ == "__main__":
    unittest.main()
