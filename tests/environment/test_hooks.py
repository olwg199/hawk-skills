"""Tests for the PR hook, the secret hook and the git commit-msg check: python -m unittest discover -s tests"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ENV = Path(__file__).resolve().parents[2] / "environment"
PR_HOOK = ENV / "hooks" / "no_ai_in_pr.py"
SECRET_HOOK = ENV / "hooks" / "no_secret_output.py"
CHECK = ENV / "git-hooks" / "_check_message.sh"

# (command, blocked)
COMMANDS = [
    ('gh pr create --title "Fix the hook" --body "Done."', False),
    ('gh pr create --title "Fix" --body "Made by Claude"', True),
    ('gh pr create --title "Fix" --body "Drafted in Antigravity"', True),
    ('gh pr create --title "Fix" --body "Reviewed with Gemini"', True),
    ('gh pr create --title "Fix" --body "Thanks Google DeepMind"', True),
    ("gh pr create --title Fix --body @'\nIt's done.\n\nCo-authored-by: Someone\n'@", True),
    ('gh pr edit 3 --body "Generated with AI"', True),
    ('gh pr edit 3 --body "Regenerated with new seed"', False),
    ('gh pr create --title "Support philanthropic donors page"', False),
    ('gh issue comment 4 --body "ask anthropic"', True),
    ('gh pr create --head claude/fix-hooks --title "Fix hooks"', False),
    ("gh pr edit -R owner/repo codex/fix --title Fix", False),
    ("gh pr edit --title Fix\ngh pr edit codex/second --title Fix", False),
    ("cat <<'EOF' | gh pr create --head codex/fix --title Fix --body-file -\nDetails\nEOF", False),
    ("cat <<'EOF' | gh pr create --head codex/fix --title Fix --body-file -\nBy Codex\nEOF", True),
    ('url=$(gh pr create --head codex/fix -t"Fix" -b"Done")', False),
    ('gh pr edit 3 -t"Claude support"', True),
    ('gh pr review -cb "OpenAI"', True),
    ('gh pr comment --body "$(echo "Thanks Claude")"', True),
    ('gh pr create --base codex/main --title "Fix" --body "By AI"', True),
    ("gh pr edit --title 'Update `environment/codex/rules.md`'", False),
    ('gh pr create --title "Update CLAUDE.md and .claude/settings"', False),
    ('gh pr create --title "Update GEMINI.md, .gemini/config and .antigravity"', False),
    ('gh pr view 3 --json title', False),
    ('git commit -m "Claude"', False),
    ("cat environment/claude/rules.md", False),
]
# (command, blocked)
SECRET_COMMANDS = [
    (r"if (Test-Path .\.env) { Get-Content .\.env }", True),
    (r"if ($ready) { gc .\.env.example }", False),
    (r"Get-Content .\secrets.json", True),
    ("Get-ChildItem Env:", True),
    ("gci -Path Env: | Format-Table", True),
    ("Get-Item Env:EXAMPLE", True),
    ("Get-ChildItem Env: -Name", False),
    ("Get-ChildItem Env: | Select-Object -ExpandProperty Name", False),
    ("Get-ChildItem Env: | Select-Object Name,Value", True),
    ("Get-ChildItem -Path src", False),
    ("cat .env", True),
    ("cat .env.local", True),
    ("cat .env.example", False),
    ("cat .env.production.local", True),
    ("cat .env.local.example", False),
    ("grep -rn process.env src/", False),
    ("rg import.meta.env src", False),
    ("jq '.key' package.json", False),
    ("head secrets.json", True),
    ("cat AuthKey.p8", True),
    ("cat AuthKey.P8", True),
    ("cat <.env", True),
    ("cat .env*", True),
    ("cat ./*.pem", True),
    ("cat .env > copy.txt", True),
    ("grep x 2>/dev/null .env", True),
    ("cat > /dev/stderr .env", True),
    ("cat >&2 .env", True),
    ("cat 2>&1 server.pem", True),
    ("cd app\ncat .env", True),
    ("x=$(cat AuthKey.p8)", True),
    ("ls && sudo cat key.pem", True),
    ("cat ~/Documents/Certificates/dist.cer", True),
    ("cat ~/Documents/Certificates/README.md", False),
    ("printenv", True),
    ("ls; printenv HOME", True),
    ('git commit -m "Block printenv in the secret hook"', False),
    ("env", True),
    ("cd app; env | sort", True),
    ("env FOO=1 python x.py", False),
    ("npm run env", False),
    ("dotnet user-secrets list", True),
    ("security find-generic-password -s build -w", True),
    ("security find-generic-password -s build", False),
    ("security find-generic-password -ws build", True),
    ("security find-internet-password -gs host", True),
    ('git commit -m "dotnet user-secrets list is blocked"', False),
    ('git commit -m "Block security find-generic-password -s build -w"', False),
    ('git commit -m "Title\n\nOpen the .env docs"', False),
    ('git commit -m "Tell users to open the .env file"', False),
    ('gh pr create --body "more checks for secrets.json"', False),
    ("cat > notes.md <<'EOF'\nKeep the key in AuthKey.p8\nEOF", False),
    ("cat > notes.md <<'EOF'\nCertificates live in ~/Documents/Certificates\nEOF", False),
    ("cat src/keyboard.key.ts", False),
    ("cat README.md", False),
]
# (path, blocked)
SECRET_READS = [
    ("/app/.env", True),
    ("/app/.env.example", False),
    ("/app/.env.development.local", True),
    ("/app/AuthKey.p8", True),
    ("/app/AuthKey.P8", True),
    ("/app/Program.cs", False),
    ("/home/me/Documents/Certificates/dist.cer", True),
    ("/home/me/Documents/Certificates/README.md", False),
]
# (message, rejected)
MESSAGES = [
    ("Move environment/claude/rules.md and environment/antigravity/rules.md.\n", False),
    ("Edit claude.md, GEMINI.md, .gemini and the .Claude folder.\n", False),
    ("Merge branch 'claude/foo' into main\n", False),
    ("Fix the hook.\n# ------------------------ >8 ------------------------\ndiff --git a/x b/x\n+claude\n", False),
    ("Update a/b.md c/d.md and claude/x.py\n", False),
    ("Add Claude/Codex support\n", True),
    ("Add Gemini/Antigravity notes\n", True),
    ("Fix.\n\nCo-authored-by: X <x@y>\n", True),
    ("See https://claude.ai/code\n", True),
    ("Generated with AI\n", True),
    ("Fix \U0001F916\n", True),
]
# Plain sentences both checks must judge the same way: (text, forbidden).
PARITY = [
    ("Made by Codex", True),
    ("Thanks OpenAI", True),
    ("Reviewed by AI", True),
    ("Update `environment/codex/rules.md`", False),
    ("Regenerated with new seed", False),
    ("Add mesh generated with TRELLIS", False),
    ("Support philanthropic donors page", False),
    ("Rename Claudette sample", False),
    ("Fix review notes from Claude", True),
    ("Fix review notes from Gemini", True),
    ("Made in Antigravity", True),
    ("Thanks Google DeepMind", True),
    ("Thanks Anthropic", True),
    ("Generated with AI", True),
    ("Co-authored-by: Someone", True),
    ("Add ai-generated textures", True),
]


def pr_hook(command):
    stdin = json.dumps({"tool_input": {"command": command}})
    return subprocess.run([sys.executable, "-I", str(PR_HOOK)], input=stdin, capture_output=True, text=True).returncode


def agy_pr_hook(command):
    stdin = json.dumps({"hookEventName": "PreToolUse", "toolCall": {"name": "run_command", "args": {"CommandLine": command}}})
    res = subprocess.run([sys.executable, "-I", str(PR_HOOK)], input=stdin, capture_output=True, text=True)
    if res.returncode != 0:
        raise AssertionError(res.stderr)
    return json.loads(res.stdout)["decision"] == "deny"


def secret_hook(tool_input):
    stdin = json.dumps({"tool_input": tool_input})
    return subprocess.run([sys.executable, "-I", str(SECRET_HOOK)], input=stdin, capture_output=True, text=True).returncode


def agy_secret_hook(name, args):
    stdin = json.dumps({"hookEventName": "PreToolUse", "toolCall": {"name": name, "args": args}})
    res = subprocess.run([sys.executable, "-I", str(SECRET_HOOK)], input=stdin, capture_output=True, text=True)
    if res.returncode != 0:
        raise AssertionError(res.stderr)
    return json.loads(res.stdout)["decision"] == "deny"


def commit_check(message):
    with tempfile.NamedTemporaryFile("wb", delete=False) as f:
        f.write(message.encode("utf-8"))
    try:
        return subprocess.run(["sh", str(CHECK), Path(f.name).as_posix()], capture_output=True).returncode
    finally:
        os.unlink(f.name)


class PrHookTest(unittest.TestCase):
    def test_commands(self):
        for command, blocked in COMMANDS:
            with self.subTest(command=command):
                self.assertEqual(pr_hook(command), 2 if blocked else 0)
                self.assertEqual(agy_pr_hook(command), blocked)

    def test_bad_input_passes(self):
        code = subprocess.run([sys.executable, "-I", str(PR_HOOK)], input=b"not json", capture_output=True).returncode
        self.assertEqual(code, 0)


class SecretHookTest(unittest.TestCase):
    def test_commands(self):
        for command, blocked in SECRET_COMMANDS:
            with self.subTest(command=command):
                self.assertEqual(secret_hook({"command": command}), 2 if blocked else 0)
                self.assertEqual(agy_secret_hook("run_command", {"CommandLine": command}), blocked)

    def test_file_reads(self):
        for path, blocked in SECRET_READS:
            with self.subTest(path=path):
                self.assertEqual(secret_hook({"file_path": path}), 2 if blocked else 0)
                for key in ("Path", "AbsolutePath", "TargetFile"):
                    self.assertEqual(agy_secret_hook("read_file", {key: path}), blocked, key)

    def test_bad_input_passes(self):
        code = subprocess.run([sys.executable, "-I", str(SECRET_HOOK)], input=b"not json", capture_output=True).returncode
        self.assertEqual(code, 0)


@unittest.skipUnless(shutil.which("sh"), "needs sh")
class CommitMessageTest(unittest.TestCase):
    def test_messages(self):
        for message, rejected in MESSAGES:
            with self.subTest(message=message):
                self.assertEqual(commit_check(message), 1 if rejected else 0)

    def test_both_checks_agree_on_plain_text(self):
        for text, forbidden in PARITY:
            with self.subTest(text=text):
                self.assertEqual(commit_check(text + "\n"), 1 if forbidden else 0)
                self.assertEqual(pr_hook(f'gh pr create --title "{text}"'), 2 if forbidden else 0)
                self.assertEqual(agy_pr_hook(f'gh pr create --title "{text}"'), forbidden)


if __name__ == "__main__":
    unittest.main()
