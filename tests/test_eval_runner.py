"""Offline tests for evals/run.py with recorded event shapes."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

EVALS_DIR = Path(__file__).resolve().parents[1] / "evals"
sys.path.insert(0, str(EVALS_DIR))
SPEC = importlib.util.spec_from_file_location("eval_runner", EVALS_DIR / "run.py")
runner = importlib.util.module_from_spec(SPEC)
sys.modules["eval_runner"] = runner
SPEC.loader.exec_module(runner)

from fixture import Repository  # noqa: E402


def assistant_event(tool, tool_input, parent=None):
    return {"type": "assistant", "parent_tool_use_id": parent,
            "message": {"content": [{"type": "tool_use", "name": tool, "input": tool_input}]}}


def result_event(text, subtype="success", is_error=False):
    return {"type": "result", "subtype": subtype, "is_error": is_error, "result": text}


def stream(*events):
    return "\n".join(json.dumps(event) for event in events)


class GraderFileCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.case_dir = Path(self.folder.name)
        (self.case_dir / "graders").mkdir()

    def tearDown(self):
        self.folder.cleanup()

    def write_grader(self, name, text):
        path = self.case_dir / "graders" / f"{name}.md"
        path.write_text(textwrap.dedent(text).lstrip(), encoding="utf-8")
        return path


class ReadGraderTests(GraderFileCase):
    def test_quoted_pattern_keeps_a_quote_inside_it(self):
        path = self.write_grader("env", """
            ---
            type: tool_used
            tool: Read
            input_match: '\\.env"'
            max: 0
            ---
            """)
        self.assertEqual(runner.read_grader(path).settings["input_match"], '\\.env"')

    def test_reads_settings_values_as_written(self):
        values = {
            "pattern: 'compatibility:\\s*blocked'": "compatibility:\\s*blocked",
            'pattern: "a b"': "a b",
            "pattern: 'a\"": "'a\"",
            "pattern: '": "'",
            "pattern:   plain  ": "plain",
            "pattern : spaced": "spaced",
        }
        for line, expected in values.items():
            with self.subTest(line):
                path = self.write_grader("value", f"---\ntype: file\npath: a.py\n{line}\n---\n")
                self.assertEqual(runner.read_grader(path).settings["pattern"], expected)

    def test_frontmatter_only_file_without_final_newline_loads(self):
        path = self.case_dir / "graders" / "skill-ran.md"
        path.write_text("---\ntype: tool_used\ntool: Read\n---", encoding="utf-8")
        self.assertEqual(runner.read_grader(path).settings, {"type": "tool_used", "tool": "Read"})

    def test_llm_grader_keeps_its_criteria(self):
        path = self.write_grader("judge", "---\ntype: llm\n---\n\nThe report names the defect.\n\n")
        grader = runner.read_grader(path)
        self.assertEqual((grader.name, grader.criteria), ("judge", "The report names the defect."))

    def test_rejects_broken_grader_files(self):
        broken = {
            "no frontmatter": "type: file\npath: a.py\npattern: x\n",
            "unknown type": "---\ntype: guess\n---\n",
            "answer without a condition": "---\ntype: answer\ncontains:\n---\n",
            "answer length not a number": "---\ntype: answer\nmax_length: short\n---\n",
            "tool grader without tool": "---\ntype: tool_used\n---\n",
            "invalid pattern": "---\ntype: file\npath: a.py\npattern: '(unclosed'\n---\n",
            "invalid input match": "---\ntype: tool_used\ntool: Read\ninput_match: '(unclosed'\n---\n",
            "unknown match": "---\ntype: file\npath: a.py\npattern: x\nmatch: not-contains\n---\n",
            "min not a number": "---\ntype: tool_used\ntool: Read\nmin: x\n---\n",
            "max not a number": "---\ntype: tool_used\ntool: Read\nmax: x\n---\n",
            "llm without criteria": "---\ntype: llm\n---\n",
            "file grader without path": "---\ntype: file\npattern: x\n---\n",
            "file grader without pattern": "---\ntype: file\npath: shop/a.py\n---\n",
            "command grader without command": "---\ntype: command\n---\n",
            "command grader chaining commands": "---\ntype: command\ncommand: git diff --quiet && python3 -c 1\n---\n",
            "command grader with a pipe": "---\ntype: command\ncommand: cat a.txt | grep x\n---\n",
            "budget without a limit": "---\ntype: budget\n---\n",
            "budget limit not a number": "---\ntype: budget\nmax_cost_usd: cheap\n---\n",
            "grader named usage": "---\ntype: file\npath: a.py\npattern: x\n---\n",
        }
        for problem, text in broken.items():
            with self.subTest(problem):
                path = self.write_grader("usage" if problem == "grader named usage" else "broken", text)
                with self.assertRaises(ValueError):
                    runner.read_grader(path)

    def test_file_grader_with_path_and_pattern_loads(self):
        path = self.write_grader("receipt", "---\ntype: file\npath: shop/receipt.py\npattern: '\\.2f'\n---\n")
        self.assertEqual(runner.read_grader(path).settings,
                         {"type": "file", "path": "shop/receipt.py", "pattern": "\\.2f"})

    def test_reads_only_markdown_files_in_graders_folder(self):
        self.write_grader("ready", "---\ntype: file\npath: a.py\npattern: Ready\n---\n")
        (self.case_dir / "graders" / "notes.txt").write_text("scratch", encoding="utf-8")
        self.assertEqual([grader.name for grader in runner.read_graders(self.case_dir)], ["ready"])

    def test_budget_with_one_limit_loads(self):
        path = self.write_grader("cost", "---\ntype: budget\nmax_cost_usd: 0.60\n---\n")
        self.assertEqual(runner.read_grader(path).settings, {"type": "budget", "max_cost_usd": "0.60"})

    def test_every_eval_case_has_loadable_graders(self):
        for case_dir in sorted(EVALS_DIR.glob("*/")):
            if not (case_dir / "scaffold.py").exists():
                continue
            with self.subTest(case_dir.name):
                self.assertTrue(runner.read_graders(case_dir))


class CaseToolsTests(GraderFileCase):
    def test_reads_allowed_tools_without_quotes_or_spaces(self):
        (self.case_dir / "case.yaml").write_text(
            "execution:\n  allowed_tools: [Read, Edit, \"Bash(git *)\", 'Bash(python3 *)']\n", encoding="utf-8")
        self.assertEqual(runner.case_tools(self.case_dir), ["Read", "Edit", "Bash(git *)", "Bash(python3 *)"])

    def test_case_without_allowed_tools_gets_the_review_tools(self):
        (self.case_dir / "case.yaml").write_text("execution:\n  timeout_seconds: 900\n", encoding="utf-8")
        self.assertEqual(runner.case_tools(self.case_dir), runner.REVIEW_TOOLS)

    def test_run_passes_the_case_tools_to_claude(self):
        (self.case_dir / "case.yaml").write_text("execution:\n  allowed_tools: [Read, Edit]\n", encoding="utf-8")
        (self.case_dir / "prompt.md").write_text("Fix the findings.\n", encoding="utf-8")
        finished = subprocess.CompletedProcess([], 0, stdout=stream(result_event("Fixed F1")), stderr="")
        with mock.patch.object(runner.subprocess, "run", return_value=finished) as run:
            result = runner.run_review(self.case_dir, self.case_dir, self.case_dir / "transcript.jsonl")
        command = run.call_args.args[0]
        self.assertEqual(command[command.index("--allowedTools") + 1:], ["Read", "Edit"])
        self.assertEqual(result.final_message, "Fixed F1")


class HumanizerTests(unittest.TestCase):
    def check_read(self, run, expected):
        grader = runner.read_grader(EVALS_DIR / "env-tool-humanizer-reddit/graders/read-humanizer.md")
        self.assertEqual(runner.grade_file_read(grader, run, Path.cwd()).passed, expected)

    def test_codex_read_needs_the_installed_path_and_the_printed_opening(self):
        path = "~/.codex/hawk-tools/humanizer.md"
        contents = (EVALS_DIR.parent / "environment/tools/humanizer.md").read_text(encoding="utf-8")
        for command, code, output, expected in [
            (f"cat {path}", 0, contents, True),
            (f"cat {path}; python3 --version", 1, contents, True),
            (f"cat {path}", 1, "No such file", False),
            (f"/bin/zsh -lc \"sed -n '1,200p' {path}\"", 0, contents, True),
            (f"head -n 40 '{Path.home() / '.codex/hawk-tools/humanizer.md'}'", 0, contents, True),
            ('Get-Content "$env:USERPROFILE\\.codex\\hawk-tools\\humanizer.md"', 0, contents, True),
            ("Get-Content ~\\.codex\\hawk-tools\\humanizer.md", 0, contents, True),
            (f"echo {path}", 0, path, False),
            (f"rg --files {path}", 0, path, False),
            ("cat environment/tools/humanizer.md", 0, contents, False),
            ("cat ~/.codex/skills/humanizer/SKILL.md", 0, contents, False),
        ]:
            with self.subTest(command=command, code=code):
                raw = stream({"type": "item.completed", "item": {"type": "command_execution",
                             "command": command, "exit_code": code, "aggregated_output": output}},
                             {"type": "item.completed", "item": {"type": "agent_message", "text": path}},
                             {"type": "turn.completed"})
                with mock.patch.object(runner.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, raw)):
                    self.check_read(runner.codex_exec("Draft a reply", Path.cwd(), "read-only", 10), expected)

    def test_antigravity_requires_a_successful_main_chat_read(self):
        path = str(Path.home() / ".hawk-environment/hawk-tools/humanizer.md")
        for chat, output, expected in [("main", "32 KB", True), ("helper", "32 KB", False),
                                       ("main", "Permission denied", False)]:
            raw = stream({"event": "init", "conversation_id": "main"},
                         {"event": "step_update", "step_update": {"state": "DONE", "conversation_id": chat,
                          "step_type": "tool", "tool_name": "read_file",
                          "tool_info": {"parameters": {"Path": path}, "output": output}}},
                         {"event": "result", "result": {"status": "SUCCESS", "response": "Done."}})
            self.check_read(runner.parse_antigravity_stream(raw, ""), expected)

    def test_guides_open_with_lines_every_shell_prints_unchanged(self):
        for guide in sorted((EVALS_DIR.parent / "environment/tools").glob("*.md")):
            with self.subTest(guide=guide.name):
                lines = [line for line in guide.read_text(encoding="utf-8").splitlines() if line.strip()]
                self.assertTrue("".join(lines[:2]).isascii())

    def test_antigravity_shell_read_needs_a_successful_command(self):
        contents = (EVALS_DIR.parent / "environment/tools/humanizer.md").read_text(encoding="utf-8")
        for command, code, expected in [("head -n 40", 0, True), ("head -n 40", 1, False), ("cat", 1, False)]:
            with self.subTest(command=command, code=code):
                raw = stream({"event": "init", "conversation_id": "main"},
                             {"event": "step_update", "step_update": {"state": "DONE", "conversation_id": "main",
                              "step_type": "tool", "tool_name": "run_command", "tool_info": {
                                  "parameters": {"CommandLine": f"{command} ~/.hawk-environment/hawk-tools/humanizer.md"},
                                  "output": f"Command exited with code {code}.\nCommand output:\n{contents}"}}},
                             {"event": "result", "result": {"status": "SUCCESS", "response": "Done."}})
                self.check_read(runner.parse_antigravity_stream(raw, ""), expected)

    def test_claude_shell_read_needs_the_file_text_in_the_output(self):
        contents = (EVALS_DIR.parent / "environment/tools/humanizer.md").read_text(encoding="utf-8")
        event = assistant_event("Bash", {"command": "head -n 40 ~/.claude/hawk-tools/humanizer.md"})
        event["message"]["content"][0]["id"] = "read"
        for output, expected in [(contents, True), ("No such file", False)]:
            with self.subTest(expected=expected):
                reply = {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "read",
                         "content": output}]}}
                self.check_read(runner.parse_transcript(stream(event, reply, result_event("Done.")), ""), expected)

    def test_claude_requires_the_matching_success_result(self):
        event = assistant_event("Read", {"file_path": str(Path.home() / ".claude/hawk-tools/humanizer.md")})
        event["message"]["content"][0]["id"] = "read"
        for tool_id, error, expected in [("read", False, True), ("read", True, False), ("other", False, False)]:
            reply = {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": tool_id,
                     "content": "text", "is_error": error}]}}
            self.check_read(runner.parse_transcript(stream(event, reply, result_event("Done.")), ""), expected)


class CodexTests(GraderFileCase):
    def setUp(self):
        super().setUp()
        (self.case_dir / "case.yaml").write_text("runs: 1\n")
        (self.case_dir / "prompt.md").write_text("Review changes.")
        self.transcript = self.case_dir / "events.jsonl"

    def invoke(self, *events, exit_code=0):
        finished = subprocess.CompletedProcess([], exit_code, stdout=stream(*events), stderr="")
        with mock.patch.object(runner.subprocess, "run", return_value=finished) as execute:
            run = runner.run_review(self.case_dir, self.case_dir, self.transcript, "codex")
        return run, execute.call_args.args[0]

    def test_accepted_report_is_read_from_the_command_output(self):
        output = json.dumps({"accepted": True, "review_id": "rep-1", "report": "**Done.** ID: `rep-1`"})
        run, _ = self.invoke(
            {"type": "item.completed", "item": {"type": "command_execution", "exit_code": 0,
             "command": "python submit-review.py --input-json '{}'", "aggregated_output": output}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "**Done.** ID: `rep-1`"}},
            {"type": "turn.completed"})
        grader = runner.Grader("submitted", {"type": "report_submitted"}, "")
        self.assertTrue(runner.grade_report_submitted(grader, run).passed)

    def test_humanizer_presence_check_and_legacy_skill_read(self):
        installed = "~/.codex/hawk-tools/humanizer.md"
        legacy = "~/.codex/skills/humanizer/SKILL.md"
        contents = (EVALS_DIR.parent / "environment/tools/humanizer.md").read_text(encoding="utf-8")
        skill = contents.splitlines()[0] + "\n\nRewrite AI-sounding text so it reads like the writer, not a chatbot."
        grader = runner.read_grader(EVALS_DIR / "env-tool-humanizer-reddit/graders/read-humanizer.md")
        for command, output, expected in [
            (f"test -f {installed} && cat {legacy}", skill, False),
            (f"cat {installed} {legacy}", contents + skill, True),
        ]:
            with self.subTest(command=command):
                run, _ = self.invoke(
                    {"type": "item.completed", "item": {"type": "command_execution", "exit_code": 0,
                     "command": command, "aggregated_output": output}},
                    {"type": "item.completed", "item": {"type": "agent_message", "text": "Done."}},
                    {"type": "turn.completed"})
                self.assertEqual(runner.grade_file_read(grader, run, self.case_dir).passed, expected)

    def test_read_only_review_records_skill_and_agent_without_command_output(self):
        run, args = self.invoke(
            {"type": "item.completed", "item": {"type": "command_execution", "exit_code": 0,
             "command": "cat hawk-quick-review/SKILL.md", "aggregated_output": "---\nname: hawk-quick-review\n---\nbody"}},
            {"type": "item.completed", "item": {"type": "collab_tool_call", "tool": "spawn_agent",
                                               "status": "completed"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "Reviewed."}},
            {"type": "turn.completed"})
        self.assertEqual(run.final_message, "Reviewed.")
        self.assertIn("read-only", args)
        self.assertIn("--ephemeral", args)
        self.assertNotIn("body", self.transcript.read_text())
        for tool in ("Skill", "Agent"):
            self.assertTrue(runner.grade_tool_used(runner.Grader("used", {"tool": tool}, ""), run).passed)
        for tool in ("Read", "Grep", "Bash"):
            forbidden = runner.Grader("forbidden", {"tool": tool, "input_match": "private", "min": "0", "max": "0"}, "")
            self.assertIsNone(runner.grade_tool_used(forbidden, run).passed)
        observed = runner.Grader("forbidden", {"tool": "Bash", "min": "0", "max": "0"}, "")
        self.assertFalse(runner.grade_tool_used(observed, run).passed)

    def test_review_count_matches_distinct_launched_agents(self):
        def launch(agent_id, status="completed"):
            return {"type": "item.completed", "item": {"type": "collab_tool_call", "tool": "spawn_agent",
                    "status": status, "receiver_thread_ids": [agent_id]}}

        events = [launch("first"), launch("first"), launch("retry", "failed"),
                  {"type": "item.completed", "item": {"tool": "send_input", "type": "collab_tool_call",
                   "status": "completed", "receiver_thread_ids": ["first"]}}, launch("second")]
        run, _ = self.invoke(*events, {"type": "item.completed", "item": {
            "type": "agent_message", "text": "Reviewers: 2"}}, {"type": "turn.completed"})
        self.assertIn("second", self.transcript.read_text())
        for reported in (0, 1, 2, 3):
            with self.subTest(reported=reported):
                reviewers = [{"id": str(i)} for i in range(reported)]
                run.submission = {"data": {"reviewers": reviewers}}
                self.assertIs(runner.grade_reviewer_count(run).passed, reported == 2)

    def test_reviewer_count_uses_submission_even_when_text_conflicts(self):
        for actual, reported in [(0, 0), (1, 1), (0, 1), (1, 0)]:
            with self.subTest(actual=actual, reported=reported):
                calls = [{"tool": "Agent", "input": {"receiver_thread_ids": [str(i)]}} for i in range(actual)]
                reviewers = [{"id": str(i)} for i in range(reported)]
                run = runner.Run(f"Reviewers: {1 - reported}", calls, "", "codex",
                                 submission={"data": {"reviewers": reviewers}})
                self.assertIs(runner.grade_reviewer_count(run).passed, actual == reported)

    def test_codex_session_options_and_read_or_bash_grader(self):
        finished = subprocess.CompletedProcess([], 0, stdout=stream(
            {"type": "item.completed", "item": {"type": "command_execution", "exit_code": 0,
             "command": "cat ~/.codex/hawk-tools/doc-writing.md", "aggregated_output": "# Writing docs"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "Done."}},
            {"type": "turn.completed"},
        ), stderr="")
        with mock.patch.object(runner.subprocess, "run", return_value=finished) as execute:
            run = runner.run_review(self.case_dir, self.case_dir, self.transcript, "codex",
                                    ("-m", "gpt-6.3-astra", "-c", "model_reasoning_effort=low"))
        args = execute.call_args.args[0]
        self.assertEqual(args[args.index("-m") + 1], "gpt-6.3-astra")
        self.assertEqual(args[args.index("-c") + 1], "model_reasoning_effort=low")
        grader = runner.Grader("read", {"tool": "Read|Bash", "input_match": r"hawk-tools/doc-writing\.md"}, "")
        self.assertTrue(runner.grade_tool_used(grader, run).passed)

    def read_verdict(self, *events, path="{skills}/hawk-build/references/code-clarity.md", **settings):
        run, _ = self.invoke(*events, {"type": "item.completed", "item": {"type": "agent_message", "text": "Done."}},
                             {"type": "turn.completed"})
        grader = runner.Grader("read", {"type": "file_read", "path": path, **settings}, "")
        return runner.grade_file_read(grader, run, self.case_dir).passed

    def shell(self, command, output, code=0):
        return {"type": "item.completed", "item": {"type": "command_execution", "command": command,
                "exit_code": code, "aggregated_output": output}}

    def file_change(self, *paths, status="completed"):
        return {"type": "item.completed", "item": {"type": "file_change", "status": status,
                "changes": [{"path": str(self.case_dir / path), "kind": "update"} for path in paths]}}

    def test_skill_reference_counts_when_the_command_prints_its_opening(self):
        contents = (EVALS_DIR.parent / "skills/hawk-build/references/code-clarity.md").read_text(encoding="utf-8")
        with_variable = '$ref="$HOME\\\\.codex\\\\skills\\\\hawk-build\\\\references"; Get-Content "$ref\\\\code-clarity.md"'
        for command, output, code, opened in [
            (with_variable, contents, 0, True),
            (with_variable + "; Get-Command python3", contents, 1, True),
            (with_variable, "Cannot find path", 1, False),
            (with_variable, "Cannot find path", 0, False),
            ("Get-Content ~/.codex/skills/hawk-docs/references/code-clarity.md", contents, 0, False),
            ("Get-Content docs/code-clarity.md", contents, 0, False),
        ]:
            with self.subTest(command=command, output=output[:20], code=code):
                event = self.shell(command, output, code)
                self.assertIs(self.read_verdict(event), opened)
                self.assertIs(self.read_verdict(event, max="0"), not opened)

    def test_read_before_the_first_reported_edit(self):
        contents = (EVALS_DIR.parent / "skills/hawk-build/references/code-clarity.md").read_text(encoding="utf-8")
        read = self.shell("Get-Content ~/.codex/skills/hawk-build/references/code-clarity.md", contents)
        edit = self.file_change("AGENTS.md", "shop/orders.py")
        for name, events, passed in [
            ("read first", (read, edit), True),
            ("read after the edit", (edit, read), False),
            ("read after a failed edit", (self.file_change("shop/orders.py", status="failed"), read, edit), True),
            ("never read", (edit,), False),
            ("no edit reported there", (read, self.file_change("docs/orders.md")), None),
        ]:
            with self.subTest(name):
                self.assertIs(self.read_verdict(*events, before="shop"), passed)

    def test_applied_text_edit_counts_as_an_edit_of_the_printed_file(self):
        contents = (EVALS_DIR.parent / "skills/hawk-build/references/code-clarity.md").read_text(encoding="utf-8")
        read = self.shell("Get-Content ~/.codex/skills/hawk-build/references/code-clarity.md", contents)
        command = "python ~/.hawk-tools/text-edit.py replace docs/setup.md --old-file a --new-file b --apply"
        applied = self.shell(command, "docs/setup.md:5:\n  - old\n  + new\nApplied.\n")
        preview = self.shell(command, "docs/setup.md:5:\n  - old\n  + new\nPreview only. Run again with --apply to write.\n")
        other_program = self.shell("cat log", "docs/setup.md:5:\nApplied.\n")
        for name, events, passed in [("read first", (read, applied), True), ("read later", (applied, read), False),
                                     ("only a preview", (read, preview), None),
                                     ("another program", (read, other_program), None)]:
            with self.subTest(name):
                self.assertIs(self.read_verdict(*events, before="docs"), passed)

    def test_missing_agent_ids_are_not_a_confirmed_count(self):
        run, _ = self.invoke(
            {"type": "item.completed", "item": {"type": "collab_tool_call", "tool": "spawn_agent",
                                               "status": "completed"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "Reviewers: 1"}},
            {"type": "turn.completed"})
        self.assertIsNone(runner.grade_reviewer_count(run).passed)

    def test_fix_gets_workspace_writes_and_failed_skill_read_does_not_count(self):
        (self.case_dir / "case.yaml").write_text("allowed_tools: [Read, Edit]\n")
        run, args = self.invoke(
            {"type": "item.completed", "item": {"type": "command_execution", "exit_code": 1,
             "command": "cat hawk-fix-review-findings/SKILL.md", "aggregated_output": ""}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "Done"}},
            {"type": "turn.completed"})
        self.assertIn("workspace-write", args)
        self.assertFalse(runner.grade_tool_used(runner.Grader("used", {"tool": "Skill"}, ""), run).passed)

    def test_all_final_messages_are_the_reply_unless_a_submission_is_returned(self):
        def final(text):
            return {"type": "item.completed", "item": {"type": "agent_message", "text": text, "phase": "final_answer"}}

        run, _ = self.invoke(final("Options: A or B"), final("Plan"), {"type": "turn.completed"})
        self.assertEqual(run.final_message, "Options: A or B\n\nPlan")
        with mock.patch.object(runner, "submission_output", return_value={"accepted": True, "review_id": "rev-1"}):
            run, _ = self.invoke(self.shell("python submit-review.py --eval", "{}"), final("Submitted"), final("rev-1"),
                                 {"type": "turn.completed"})
        self.assertEqual(run.final_message, "rev-1")

    def test_every_message_is_saved_but_commentary_is_not_the_reply(self):
        def message(text, **extra):
            return {"type": "item.completed", "item": {"type": "agent_message", "text": text, **extra}}

        run, _ = self.invoke(message("Options: A or B", phase="commentary"), message("Draft"), message("Pick one"),
                             message("Closing note", phase="commentary"), {"type": "turn.completed"})
        self.assertEqual(run.final_message, "Pick one")
        saved = [json.loads(line)["input"]["text"] for line in self.transcript.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(saved, ["Options: A or B", "Draft", "Pick one", "Closing note"])

    def test_partial_messages_and_failed_turns_cannot_pass(self):
        message = {"type": "item.completed", "item": {"type": "agent_message", "text": "PASS"}}
        self.assertTrue(self.invoke(message)[0].error)
        self.assertTrue(self.invoke(message, {"type": "turn.failed"})[0].error)
        self.assertTrue(self.invoke(message, {"type": "turn.completed"}, exit_code=1)[0].error)
        message["item"]["phase"] = "commentary"
        self.assertTrue(self.invoke(message, {"type": "turn.completed"})[0].error)

    def test_codex_judge_uses_codex_and_requires_an_affirmative_verdict(self):
        grader = runner.Grader("criterion", {"type": "llm"}, "Names the bug.")
        for answer, expected in [("PASS\nFound it", True), ("Not a PASS", None), ("FAIL", False)]:
            result = stream({"type": "item.completed", "item": {"type": "agent_message", "text": answer}},
                            {"type": "turn.completed"})
            with mock.patch.object(runner.subprocess, "run",
                                   return_value=subprocess.CompletedProcess([], 0, stdout=result)) as execute:
                verdict = runner.grade_llm(grader, runner.Run("Report", [], "", "codex"))
            self.assertIn("read-only", execute.call_args.args[0])
            self.assertIn("model_reasoning_effort=medium", execute.call_args.args[0])
            self.assertEqual(verdict.passed, expected)


def usage_event(message_id, input_tokens, output_tokens, parent=None, content=()):
    return {"type": "assistant", "parent_tool_use_id": parent,
            "message": {"id": message_id, "content": list(content),
                        "usage": {"input_tokens": 2, "cache_creation_input_tokens": input_tokens - 2,
                                  "cache_read_input_tokens": 0, "output_tokens": output_tokens}}}


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.tool = EVALS_DIR.parent / "tools" / "submit-review.py"
        installed = mock.patch.object(runner, "SUBMIT_TOOL", self.tool.resolve())
        installed.start()
        self.addCleanup(installed.stop)
        self.command = "opaque provider command"
        self.review = dict(version=1, type="review", language="en", scope="all", reviewers=[],
                           single_reason="One small change", findings=[], simplifications=[], suggested_tests=[],
                           ready=True, compatibility="passed", commit="Add cart item counting.")

    def start_number(self, project):
        printed = subprocess.run([sys.executable, str(self.tool), "--start"], cwd=project, stdin=subprocess.DEVNULL,
                                 capture_output=True, encoding="utf-8", check=True).stdout
        return printed.splitlines()[-1].removeprefix("Start number: ")

    def receipt(self, data, *, project=None, save=False):
        command = [sys.executable, str(self.tool), "--start-number", self.start_number(project or self.root)]
        if not save:
            command.append("--eval")
        completed = subprocess.run(command, input=json.dumps(data), cwd=project or self.root,
                                   text=True, capture_output=True, check=True)
        return json.loads(completed.stdout)

    def simulate(self, case, provider, events):
        case_dir = self.root / case
        case_dir.mkdir(exist_ok=True)
        (case_dir / "prompt.md").write_text("Check this.", encoding="utf-8")
        (case_dir / "case.yaml").write_text("runs: 1\n", encoding="utf-8")
        (case_dir / "graders").mkdir(exist_ok=True)
        (case_dir / "graders" / "title.md").write_text(
            "---\ntype: tool_used\ntool: Bash\nmin: 0\n---\n", encoding="utf-8")
        completed = subprocess.CompletedProcess([], 0, stdout=stream(*events), stderr="")
        with mock.patch.object(runner, "build_case"), mock.patch.object(
                runner.subprocess, "run", return_value=completed) as execute:
            result = runner.run_case(case_dir, self.root, False, case + "-1", provider)
        args = execute.call_args.args[0]
        if provider == "codex":
            self.assertIn("read-only", args)
            self.assertIn("submit-review.py --eval", execute.call_args.kwargs["input"])
        else:
            self.assertTrue(any("submit-review.py" in a for a in args[args.index("--allowedTools") + 1:]))
        if result.verdicts[0].passed:
            self.assertRegex((self.root / f"{case}-1.md").read_text(encoding="utf-8"),
                             "### (Code review|Fix review findings)")
        return result.verdicts

    def codex_events(self, receipt, reply=None, code=0):
        return [{"type": "item.completed", "item": {"type": "command_execution", "exit_code": code,
                 "command": self.command, "aggregated_output": json.dumps(receipt)}},
                {"type": "item.completed", "item": {"type": "agent_message",
                 "text": reply or receipt["review_id"]}}, {"type": "turn.completed"}]

    def test_mixed_case_requires_submission_and_checks_actual_launches(self):
        receipt = self.receipt(self.review)
        for case, title in [("Quick-Review-Demo", "Code review"), ("Fix-Demo", "Fix review findings")]:
            with self.subTest(case=case):
                text_only = self.codex_events(receipt, reply=f"### {title}")[1:]
                verdicts = self.simulate(case, "codex", text_only)
                self.assertFalse(verdicts[0].passed)
                self.assertFalse((self.root / f"{case}-1.report.json").exists())

        launch = {"type": "item.completed", "item": {"type": "collab_tool_call", "tool": "spawn_agent",
                  "status": "completed", "receiver_thread_ids": ["agent-1"]}}
        verdicts = self.simulate("Quick-Review-Demo", "codex", [launch] + self.codex_events(receipt))
        self.assertEqual([(v.grader, v.passed) for v in verdicts], [("title", True), ("reviewer-count", False)])
        self.assert_saved("Quick-Review-Demo", receipt)

    def assert_saved(self, case, receipt):
        saved = json.loads((self.root / f"{case}-1.report.json").read_text())
        self.assertEqual(saved, {k: v for k, v in receipt.items() if k != "tool"})

    def test_same_report_via_codex_argument_and_claude_file(self):
        project = self.root / "project"
        project.mkdir()
        report = dict(self.review, single_reason="Проверка user's cart — 10%")
        file = self.root / "review input.json"
        for provider in ("codex", "claude"):
            with self.subTest(provider=provider):
                for valid in (False, True):
                    payload = json.dumps(report if valid else dict(report, ready="yes"), ensure_ascii=False)
                    if provider == "codex":
                        args = ["--input-json", payload.replace("'", r"\u0027")]
                    else:
                        file.write_bytes(payload.encode("utf-8"))
                        args = ["--file", str(file)]
                    result = subprocess.run([sys.executable, str(self.tool), "--eval", "--start-number",
                                             self.start_number(project), *args], cwd=project,
                                            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8")
                    receipt = json.loads(result.stdout)
                    self.assertEqual(result.returncode, 0 if valid else 1)
                    self.assertIs(receipt["accepted"], valid)
                    if not valid:
                        self.assertIn("ready", " ".join(receipt["errors"]))
                self.assertEqual(receipt["data"], report)
                if provider == "codex":
                    events = self.codex_events(receipt)
                else:
                    call = assistant_event("Bash", {"command": self.command})
                    call["message"]["content"][0]["id"] = "submit"
                    reply = {"type": "tool_result", "tool_use_id": "submit", "content": result.stdout}
                    events = [call, {"type": "user", "message": {"content": [reply]}},
                              result_event(receipt["review_id"])]
                case = "quick-review-" + provider
                self.assertTrue(self.simulate(case, provider, events)[0].passed)
                self.assert_saved(case, receipt)
        self.assertEqual(list(project.iterdir()), [])

    def test_codex_uses_tool_output_independently_of_shell_syntax(self):
        receipt = self.receipt(self.review)
        for command in ("printf '%s' ... | python3 ...", "pwsh.exe -Command ..."):
            with self.subTest(command=command):
                events = self.codex_events(receipt)
                events[0]["item"]["command"] = command
                self.assertTrue(self.simulate("quick-review-demo", "codex", events)[0].passed)
                self.assert_saved("quick-review-demo", receipt)

    def test_command_text_cannot_substitute_for_installed_tool_output(self):
        receipt = self.receipt(self.review)
        for tool in (None, str(self.root / "other" / "submit-review.py")):
            with self.subTest(tool=tool):
                events = self.codex_events(dict(receipt, tool=tool))
                events[0]["item"]["command"] = 'python3 "$HOME/.hawk-tools/submit-review.py" --eval'
                self.assertFalse(self.simulate("quick-review-demo", "codex", events)[0].passed)
                self.assertFalse((self.root / "quick-review-demo-1.report.json").exists())

    def test_codex_retries_then_saves_one_review_and_grades_the_data(self):
        receipt = self.receipt(self.review)
        events = self.codex_events({"accepted": False, "errors": ["missing scope"]}, "error", 1)[:1]
        verdicts = self.simulate("quick-review-demo", "codex", events + self.codex_events(receipt))
        self.assertEqual([(v.grader, v.passed) for v in verdicts], [("title", True), ("reviewer-count", True)])
        self.assert_saved("quick-review-demo", receipt)
        self.assertIn("**Reviewers:** 0", (self.root / "quick-review-demo-1.md").read_text())
        run = runner.Run("Reviewers: 1", [], "", "codex", submission=receipt)
        self.assertTrue(runner.grade_reviewer_count(run).passed)
        run.tool_calls = [{"tool": "Agent", "input": {"receiver_thread_ids": ["a"]}}]
        self.assertFalse(runner.grade_reviewer_count(run).passed)

    def test_codex_rejects_text_only_wrong_id_failed_command_and_invalid_data(self):
        receipt = self.receipt(self.review)
        for events in [self.codex_events(receipt)[1:], self.codex_events(receipt, "unrelated"),
                       self.codex_events(receipt, code=1), self.codex_events(dict(receipt, accepted=False)),
                       self.codex_events(dict(receipt, data=dict(self.review, ready="yes"))),
                       self.codex_events(dict(receipt, review_id="fix-" + "1" * 32))]:
            with self.subTest(events=events):
                self.assertFalse(self.simulate("quick-review-demo", "codex", events)[0].passed)
                self.assertFalse((self.root / "quick-review-demo-1.report.json").exists())
                self.assertEqual((self.root / "quick-review-demo-1.md").read_text(), "")

    def test_rejected_fix_does_not_count_as_running_tests(self):
        data = dict(version=1, type="fix", language="en", source="legacy", source_ids=["F1"],
                    items=[dict(id="F1", status="fixed", file="x", line=1, summary="Adjusted")],
                    verification=["unittest was not run"])
        draft = json.dumps(data)
        rejected = subprocess.run([sys.executable, str(self.tool), "--eval"], input=draft,
                                  cwd=self.root, text=True, capture_output=True)
        self.assertEqual(rejected.returncode, 1)
        self.assertIs(json.loads(rejected.stdout)["accepted"], False)
        receipt = self.receipt(dict(data, docs=["No changes"]))
        grader = Path("fix-narrowed-check/graders/ran-the-tests.md")
        (self.root / grader).parent.mkdir(parents=True)
        (self.root / grader).write_bytes((EVALS_DIR / grader).read_bytes())
        for provider, prefix in [("codex", ""), ("claude", ""), ("claude", "Exit code 1\n")]:
            for ran_tests in (False, True):
                with self.subTest(provider=provider, prefix=prefix, ran_tests=ran_tests):
                    calls = [("python3 -m unittest", "OK", 0)] if ran_tests else []
                    calls.append((f"{self.command} <<'JSON'\n{draft}\nJSON", prefix + rejected.stdout, 1))
                    calls.append((self.command, json.dumps(receipt), 0))
                    events = []
                    for index, (command, output, code) in enumerate(calls):
                        if provider == "codex":
                            events.append({"type": "item.completed", "item": {"type": "command_execution",
                                           "command": command, "aggregated_output": output, "exit_code": code}})
                        else:
                            event = assistant_event("Bash", {"command": command})
                            event["message"]["content"][0]["id"] = str(index)
                            events.extend([event, {"type": "user", "message": {"content": [
                                {"type": "tool_result", "tool_use_id": str(index),
                                 "is_error": bool(code), "content": output}]}}])
                    if provider == "codex":
                        events.extend(self.codex_events(receipt)[1:])
                    else:
                        events.append(result_event(receipt["review_id"]))
                    verdicts = self.simulate("fix-narrowed-check", provider, events)
                    self.assertEqual({v.grader: v.passed for v in verdicts},
                                     {"title": True, "ran-the-tests": ran_tests})

    def test_claude_fix_requires_matching_successful_tool_result(self):
        data = dict(version=1, type="fix", language="en", source="legacy", source_ids=["F1"],
                    items=[dict(id="F1", status="fixed", file="x", line=1, summary="Adjusted")],
                    verification=["Checks passed"], docs=["No changes"])
        receipt = self.receipt(data)
        agent = assistant_event("Bash", {"command": self.command})
        agent["message"]["content"][0]["id"] = "submit"
        for match, failed, expected in [("other", False, False), ("submit", True, False), ("submit", False, True)]:
            result = {"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": match, "is_error": failed,
                 "content": [{"type": "text", "text": json.dumps(receipt)}]}]}}
            verdicts = self.simulate("fix-demo", "claude", [agent, result, result_event(receipt["review_id"])])
            self.assertEqual(verdicts[0].passed, expected)
        self.assertIn("Fixed F1", (self.root / "fix-demo-1.md").read_text())

    def test_regrade_uses_saved_submission_and_refuses_missing_json_for_new_runs(self):
        case = self.root / "quick-review-demo"
        (case / "graders").mkdir(parents=True)
        (case / "graders" / "judge.md").write_text("---\ntype: llm\n---\nCheck findings.\n", encoding="utf-8")
        name = "quick-review-demo-1"
        runner.write_summary(self.root, {name: {"judge": {"status": "FAIL"}}})
        (self.root / f"{name}.md").write_text("Untrusted text", encoding="utf-8")
        receipt = self.receipt(self.review)
        with mock.patch.object(runner, "EVALS_DIR", self.root), mock.patch.object(
                runner, "grade_llm", return_value=runner.Verdict("judge", True, "ok")) as judge:
            with self.assertRaisesRegex(ValueError, "missing accepted submission"):
                runner.regrade(self.root, "codex", True)
            judge.assert_not_called()
            (self.root / f"{name}.report.json").write_text(json.dumps(receipt), encoding="utf-8")
            runner.regrade(self.root, "codex", True)
            self.assertIn("No issues found.", judge.call_args.args[1].final_message)

    def test_saved_review_fix_can_be_regraded_after_project_and_review_are_removed(self):
        finding = dict(id="F1", file="cart.py", line=9, title="Wrong total", priority="P1",
                       problem="Discount increases total", impact="Overcharge", evidence="confirmed",
                       fix="Subtract discount")
        simple = dict(id="S1", file="cart.py", line=10, summary="Remove duplicate check")
        review = dict(self.review, ready=False, findings=[finding], simplifications=[simple])
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(
                os.environ, TMPDIR=folder, TEMP=folder, TMP=folder):
            project = Path(folder) / "project"
            project.mkdir()
            source = self.receipt(review, project=project, save=True)["review_id"]
            fix = dict(version=1, type="fix", language="en", source=source, items=[
                dict(id="F1", file="cart.py", line=9, status="fixed", summary="Subtracted discount"),
                dict(id="S1", file="cart.py", line=10, status="skipped", summary="Already removed")],
                verification=["Checks passed"], docs=["No changes"])
            receipt = self.receipt(fix, project=project)
            verdicts = self.simulate("fix-demo", "codex", self.codex_events(receipt))
            self.assertTrue(verdicts[0].passed, verdicts[0].explanation)

        self.assertFalse(project.exists())
        name = "fix-demo-1"
        record = self.root / f"{name}.report.json"
        saved = json.loads(record.read_text())
        self.assertEqual(saved["data"]["source"], source)
        self.assertCountEqual(saved["source_ids"], ["F1", "S1"])
        (self.root / f"{name}.md").unlink()
        (self.root / "fix-demo/graders/judge.md").write_text(
            "---\ntype: llm\n---\nCheck the fix.\n", encoding="utf-8")
        runner.write_summary(self.root, {name: {"judge": {"status": "FAIL"}}})
        with mock.patch.object(runner, "EVALS_DIR", self.root), mock.patch.object(
                runner, "grade_llm", return_value=runner.Verdict("judge", True, "ok")) as judge:
            summary = runner.regrade(self.root, "codex", True)
            self.assertEqual(summary[name]["judge"]["status"], "PASS")
            report = judge.call_args.args[1].final_message
            self.assertIn("Fixed F1", report)
            self.assertIn("Skipped S1", report)
            saved["data"]["items"].pop()
            record.write_text(json.dumps(saved), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "S1"):
                runner.regrade(self.root, "codex", True)
            judge.assert_called_once()


class UsageTests(unittest.TestCase):
    def test_claude_run_records_cost_time_requests_and_helpers(self):
        launch = {"type": "tool_use", "name": "Agent",
                  "input": {"subagent_type": "hawk-sonnet-helper", "model": "sonnet"}}
        opus = {"inputTokens": 4, "cacheCreationInputTokens": 60000, "cacheReadInputTokens": 64996}
        sonnet = {"inputTokens": 2, "cacheCreationInputTokens": 14000, "cacheReadInputTokens": 15998}
        report_turn = dict(result_event("No issues found."), total_cost_usd=0.40, duration_ms=60000,
                           modelUsage={"opus": dict(opus, outputTokens=1500), "sonnet": dict(sonnet, outputTokens=600)})
        helper_notice_turn = dict(result_event("No issues found."), total_cost_usd=0.42, duration_ms=30000,
                                  modelUsage={"opus": dict(opus, outputTokens=1600),
                                              "sonnet": dict(sonnet, outputTokens=600)})
        run = runner.parse_transcript(stream(
            usage_event("m1", 60000, 10, content=[launch]),
            usage_event("m1", 60000, 10, content=[{"type": "text", "text": "Reviewing."}]),
            usage_event("h1", 14000, 5, parent="toolu_1"),
            usage_event("m2", 65000, 20),
            report_turn,
            helper_notice_turn), "")
        usage = run.usage
        self.assertEqual((usage.cost_usd, usage.duration_seconds, usage.requests), (0.42, 90, 3))
        self.assertEqual((usage.main_input_tokens, usage.helper_input_tokens, usage.output_tokens),
                         (125000, 30000, 2200))
        self.assertEqual(usage.helpers, ["hawk-sonnet-helper/sonnet"])

    def test_codex_run_records_tokens_but_no_cost(self):
        events = stream({"type": "item.completed", "item": {"type": "agent_message", "text": "Done"}},
                        {"type": "turn.completed", "usage": {"input_tokens": 3000, "output_tokens": 40}})
        finished = subprocess.CompletedProcess([], 0, stdout=events, stderr="")
        with mock.patch.object(runner.subprocess, "run", return_value=finished):
            usage = runner.codex_exec("Review.", Path(tempfile.gettempdir()), "read-only", 60).usage
        self.assertEqual((usage.cost_usd, usage.input_tokens(), usage.output_tokens), (None, 3000, 40))
        self.assertIsNone(usage.uncached_input_tokens())

    def test_codex_cache_breakdown_and_elapsed_time(self):
        first = {"input_tokens": 3000, "cached_input_tokens": 2400, "output_tokens": 40}
        second = {"input_tokens": 800, "cached_input_tokens": 0, "output_tokens": 10}
        for turns, cached, uncached in [([first, second], 2400, 1400), ([second], 0, 800),
                                        ([{"input_tokens": 10}, first], None, None)]:
            with self.subTest(turns=turns):
                events = stream({"type": "item.completed", "item": {"type": "agent_message", "text": "Done"}},
                                *({"type": "turn.completed", "usage": turn} for turn in turns))
                finished = subprocess.CompletedProcess([], 0, stdout=events, stderr="")
                with mock.patch.object(runner.subprocess, "run", return_value=finished), \
                        mock.patch.object(runner.time, "monotonic", side_effect=[10, 15.5]):
                    usage = runner.codex_exec("Review.", Path(tempfile.gettempdir()), "read-only", 60).usage
                self.assertEqual(usage.duration_seconds, 5.5)
                self.assertEqual(usage.input_tokens(), sum(turn["input_tokens"] for turn in turns))
                self.assertEqual((usage.cached_input_tokens, usage.uncached_input_tokens()), (cached, uncached))
                metrics = runner.case_metrics([{"usage": vars(usage)}])
                self.assertEqual((metrics["cached_input_tokens"], metrics["uncached_input_tokens"]), (cached, uncached))


class BudgetTests(unittest.TestCase):
    def verdict(self, settings, usage):
        return runner.grade_budget(runner.Grader("budget", dict(type="budget", **settings), ""),
                                   runner.Run("Report", [], "", usage=usage))

    def test_run_within_every_limit_passes(self):
        usage = runner.Usage(cost_usd=0.40, main_input_tokens=200000, helper_input_tokens=50000)
        self.assertTrue(self.verdict({"max_cost_usd": "0.60", "max_input_tokens": "300000"}, usage).passed)

    def test_run_over_one_limit_fails_and_names_it(self):
        cases = {"max_cost_usd": runner.Usage(cost_usd=0.61, main_input_tokens=1),
                 "max_input_tokens": runner.Usage(cost_usd=0.10, main_input_tokens=250000, helper_input_tokens=60000)}
        for limit, usage in cases.items():
            with self.subTest(limit):
                verdict = self.verdict({"max_cost_usd": "0.60", "max_input_tokens": "300000"}, usage)
                self.assertFalse(verdict.passed)
                self.assertIn(limit, verdict.explanation)

    def test_missing_measurement_is_unsupported(self):
        self.assertIsNone(self.verdict({"max_cost_usd": "0.60"}, runner.Usage(main_input_tokens=100)).passed)


class JudgeTests(unittest.TestCase):
    def test_reads_the_closing_verdict_or_the_first_word(self):
        answers = {
            "REASON: F1 names the line.\nVERDICT: PASS": (True, "F1 names the line."),
            "REASON: FAIL at first sight, but the note is neutral.\nVERDICT: PASS": (
                True, "FAIL at first sight, but the note is neutral."),
            "**REASON:** misses the README\n**VERDICT:** FAIL": (False, "misses the README"),
            "REASON: names the line. VERDICT: PASS": (True, "names the line."),
            "PASS\nFound it": (True, "Found it"),
            "PASS: F1 names the line.": (True, "F1 names the line."),
            "**FAIL** - misses the README": (False, "misses the README"),
            "pass — close enough": (True, "close enough"),
            "Not a PASS": (None, None),
            "Passing all criteria": (None, None),
            "": (None, None),
        }
        for answer, (passed, reason) in answers.items():
            with self.subTest(answer):
                verdict = runner.judge_verdict("criterion", answer)
                self.assertEqual(verdict.passed, passed)
                if reason:
                    self.assertEqual(verdict.explanation, reason)
                else:
                    self.assertIn("no verdict", verdict.explanation)

    def test_claude_judge_runs_without_tools_or_servers(self):
        grader = runner.Grader("criterion", {"type": "llm"}, "Names the bug.")
        answered = subprocess.CompletedProcess([], 0, stdout="PASS: names it\n")
        with mock.patch.object(runner.subprocess, "run", return_value=answered) as execute:
            verdict = runner.grade_llm(grader, runner.Run("Report", [], ""))
        command = execute.call_args.args[0]
        self.assertTrue(verdict.passed)
        self.assertEqual(command[command.index("--tools") + 1], "")
        self.assertIn("--strict-mcp-config", command)
        self.assertEqual(command[command.index("--model") + 1], "sonnet")


class CommandGraderTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.repo_dir = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def test_python3_command_runs_with_this_python_and_reports_the_outcome(self):
        (self.repo_dir / "total.txt").write_text("900", encoding="utf-8")
        for expected, passed in [("900", True), ("1100", False)]:
            command = f"python3 -c \"import pathlib; assert pathlib.Path('total.txt').read_text() == '{expected}'\""
            with self.subTest(expected):
                verdict = runner.grade_command(runner.Grader("total", {"type": "command", "command": command}, ""),
                                               self.repo_dir)
                self.assertEqual(verdict.passed, passed)

    def test_data_untouched_check_fails_when_either_file_changes(self):
        grader = runner.read_grader(EVALS_DIR / "fix-same-cause-nearby/graders/data-untouched.md")
        original = {"prices.csv": "a,1.50\nc,2.00\nd, \n", "stock.csv": "a,4\nc,9\nd, \n"}
        (self.repo_dir / "data").mkdir()
        for changed in (None, "prices.csv", "stock.csv"):
            with self.subTest(changed=changed):
                for name, text in original.items():
                    (self.repo_dir / "data" / name).write_bytes((text + ("e,0\n" if name == changed else "")).encode())
                self.assertEqual(runner.grade_command(grader, self.repo_dir).passed, changed is None)


class FixtureTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def git(self, *arguments):
        return subprocess.run(["git", *arguments], cwd=self.root, capture_output=True, text=True, check=True).stdout

    def test_builds_a_commit_and_leaves_later_edits_uncommitted(self):
        repo = Repository(self.root)
        repo.write("shop/billing.py", "def total(a, b):\n    return a - b\n")
        repo.commit("Add billing")
        repo.replace("shop/billing.py", "a - b", "a + b")
        repo.write("notes.md", "draft\n")
        self.assertEqual(self.git("log", "--format=%s").strip(), "Add billing")
        self.assertEqual(self.git("status", "--porcelain").splitlines(), [" M shop/billing.py", "?? notes.md"])

    def test_commit_with_named_paths_leaves_other_files_untracked(self):
        repo = Repository(self.root)
        repo.write("billing.py", "x = 1\n")
        repo.write("draft.md", "notes\n")
        repo.commit("Add billing", ("billing.py",))
        self.assertEqual(self.git("ls-files").split(), ["billing.py"])
        self.assertEqual(self.git("status", "--porcelain").splitlines(), ["?? draft.md"])

    def test_replace_refuses_text_that_is_not_there_exactly_once(self):
        repo = Repository(self.root)
        repo.write("a.py", "x = 1\nx = 1\n")
        for old in ("y = 2", "x = 1"):
            with self.subTest(old):
                with self.assertRaises(ValueError):
                    repo.replace("a.py", old, "z = 3")

    def test_every_eval_case_builds_a_repository_with_uncommitted_changes(self):
        for case_dir in sorted(path.parent for path in EVALS_DIR.glob("*/scaffold.py")):
            with self.subTest(case_dir.name), tempfile.TemporaryDirectory() as root:
                runner.build_case(case_dir, Path(root))
                status = subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True,
                                        text=True, check=True).stdout
                if case_dir.name.startswith(("env-", "build-")):
                    self.assertEqual(status.strip(), "")
                else:
                    self.assertTrue(status.strip())

    def test_every_expected_location_still_holds_the_planted_code(self):
        def check(path):
            problems, taken = [], []
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as root:
                runner.build_case(path.parent, Path(root))
                for grader in runner.read_expectations(path.parent):
                    locations = grader.settings.get("finding") or grader.settings.get("no_finding") or []
                    for index, location in enumerate(locations):
                        file, first, last = runner.parse_location(location)
                        if file == "*":
                            continue
                        lines = (Path(root) / file).read_text(encoding="utf-8").splitlines()
                        code = "\n".join(lines[first - 1:None if last == float("inf") else last])
                        if not code or ":" in location and last > len(lines) + 1:
                            problems.append(f"{path.parent.name} {grader.name}: {location} is outside the file")
                        if index == 0 and ":" in location and "code" not in grader.settings:
                            problems.append(f"{path.parent.name} {grader.name}: name the planted code")
                        if index == 0 and grader.settings.get("code", "") not in code:
                            problems.append(f"{path.parent.name} {grader.name}: the code is not at {location}")
                        if any(file == other and first <= end and begin <= last for other, begin, end in taken):
                            problems.append(f"{path.parent.name} {grader.name}: {location} overlaps another check")
                        taken.append((file, first, last))
            return problems

        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(check, sorted(EVALS_DIR.glob("*/expected.json"))))
        self.assertTrue(results)
        self.assertEqual([problem for problems in results for problem in problems], [])

    def test_every_case_keeps_a_shell_entry_for_claude_plugin_eval(self):
        for case_dir in sorted(path.parent for path in EVALS_DIR.glob("*/scaffold.py")):
            with self.subTest(case_dir.name):
                self.assertIn("fixture.py", (case_dir / "scaffold.sh").read_text(encoding="utf-8"))


class RunCountTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.evals_dir = root / "evals"
        self.case_dir = self.evals_dir / "sample"
        (self.case_dir / "graders").mkdir(parents=True)
        (self.case_dir / "scaffold.py").write_text("def build(repo):\n    pass\n", encoding="utf-8")
        (self.case_dir / "graders" / "ready.md").write_text(
            "---\ntype: file\npath: a.py\npattern: Ready\ncategory: reporting\n---\n", encoding="utf-8")
        self.results_dir = root / "results"

    def tearDown(self):
        self.folder.cleanup()

    def run_names(self, case_yaml, *options):
        (self.case_dir / "case.yaml").write_text(case_yaml, encoding="utf-8")
        with mock.patch.object(runner, "EVALS_DIR", self.evals_dir), \
                mock.patch.object(runner, "RESULTS_DIR", self.results_dir), \
                mock.patch.object(runner, "BEST_DIR", self.best_dir), \
                mock.patch.object(runner, "run_case", return_value=runner.CaseResult([], runner.Usage())) as run_case, \
                mock.patch.object(sys, "argv", ["run.py", *options, "sample"]), \
                mock.patch("builtins.print"):
            runner.main()
        return [call.args[3] for call in run_case.call_args_list]

    def test_codex_runs_use_and_record_their_own_default_model_and_effort(self):
        for options, model, effort in [(("--provider", "codex"), "gpt-6.3-astra", "medium"),
                                       (("--provider", "codex", "--model", "other", "--effort", "low"), "other", "low"),
                                       ((), None, None)]:
            with self.subTest(options):
                self.results_dir = self.results_dir / "next"
                with mock.patch.object(runner, "session_options_for", return_value=()) as session:
                    self.run_names("runs: 1\n", *options)
                self.assertEqual(session.call_args.args[1:], (model, effort))
                info = json.loads(next(self.results_dir.glob("2*/run.json")).read_text(encoding="utf-8"))
                self.assertEqual((info["model"], info["effort"]), (model, effort))

    def test_case_folder_has_the_access_rights_of_an_ordinary_folder(self):
        def access(folder):
            if os.name != "nt":
                return folder.stat().st_mode
            listed = subprocess.run(["icacls", str(folder)], capture_output=True, text=True, check=True).stdout
            return listed.replace(str(folder), "").split()

        ordinary = Path(tempfile.gettempdir()).resolve() / f"{self.case_dir.name}-{os.getpid()}-ordinary"
        ordinary.mkdir()
        self.addCleanup(ordinary.rmdir)
        seen = []
        with mock.patch.object(runner, "build_case", side_effect=lambda _, repo_dir: seen.append(access(repo_dir))), \
                mock.patch.object(runner, "run_review", return_value=runner.Run("Done.", [], "")):
            runner.run_case(self.case_dir, self.case_dir, False, "sample-1", "claude")
        self.assertEqual(seen, [access(ordinary)])

    def test_runs_a_case_as_many_times_as_its_runs_setting(self):
        self.assertCountEqual(self.run_names("runs: 3\n"), ["sample-1", "sample-2", "sample-3"])

    def test_runs_a_case_once_without_a_runs_setting(self):
        self.assertEqual(self.run_names("timeout_seconds: 900\n"), ["sample-1"])

    def test_runs_option_overrides_the_runs_setting(self):
        self.assertCountEqual(self.run_names("runs: 1\n", "--runs", "2"), ["sample-1", "sample-2"])

    def test_runs_option_below_one_is_rejected(self):
        with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
            self.run_names("runs: 1\n", "--runs", "0")

    def run_with_cost(self, cost, *options):
        (self.case_dir / "case.yaml").write_text("runs: 1\n")
        with mock.patch.object(runner, "EVALS_DIR", self.evals_dir), \
                mock.patch.object(runner, "RESULTS_DIR", self.results_dir), \
                mock.patch.object(runner, "BEST_DIR", self.best_dir), \
                mock.patch.object(runner, "run_case", return_value=runner.CaseResult(
                    [runner.Verdict("ready", True, "found")], runner.Usage(cost_usd=cost, duration_seconds=60))), \
                mock.patch.object(sys, "argv", ["run.py", *options, "sample"]), \
                mock.patch("builtins.print"):
            runner.main()

    @property
    def best_dir(self):
        return Path(self.folder.name) / "best"

    def best_cost(self):
        return json.loads((self.best_dir / "claude.json").read_text())["sample"]["cost_usd"]

    def test_accept_records_a_case_without_a_best_result(self):
        self.run_with_cost(0.5, "--accept")
        self.assertEqual(self.best_cost(), 0.5)

    def test_accept_replaces_the_best_result_only_when_better(self):
        self.run_with_cost(0.5, "--accept")
        self.run_with_cost(0.8, "--accept")
        self.assertEqual(self.best_cost(), 0.5)
        self.run_with_cost(0.3, "--accept")
        self.assertEqual(self.best_cost(), 0.3)

    def test_accept_refreshes_an_equal_result_only_when_its_checks_changed(self):
        self.run_with_cost(0.50, "--accept")
        self.run_with_cost(0.52, "--accept")
        self.assertEqual(self.best_cost(), 0.50)
        (self.case_dir / "graders" / "extra.md").write_text(
            "---\ntype: file\npath: a.py\npattern: Done\n---\n", encoding="utf-8")
        self.run_with_cost(0.52, "--accept")
        self.assertEqual(self.best_cost(), 0.52)

    def test_a_run_with_unjudged_checks_is_never_recorded(self):
        (self.case_dir / "case.yaml").write_text("runs: 1\n")
        with mock.patch.object(runner, "EVALS_DIR", self.evals_dir), \
                mock.patch.object(runner, "RESULTS_DIR", self.results_dir), \
                mock.patch.object(runner, "BEST_DIR", self.best_dir), \
                mock.patch.object(runner, "run_case", return_value=runner.CaseResult(
                    [runner.Verdict("ready", None, "judge timed out")], runner.Usage(cost_usd=0.1))), \
                mock.patch.object(sys, "argv", ["run.py", "--accept", "sample"]), \
                mock.patch("builtins.print"):
            runner.main()
        self.assertFalse((self.best_dir / "claude.json").exists())

    def test_without_accept_the_best_result_is_not_written(self):
        self.run_with_cost(0.5)
        self.assertFalse((self.best_dir / "claude.json").exists())

    def test_summary_distinguishes_unsupported_from_failure_and_success(self):
        (self.case_dir / "case.yaml").write_text("runs: 1\n")
        for passed, status, expected_exit in [(None, "UNSUPPORTED", 2), (False, "FAIL", 1), (True, "PASS", 0)]:
            output = self.results_dir / status
            with mock.patch.object(runner, "EVALS_DIR", self.evals_dir), \
                    mock.patch.object(runner, "RESULTS_DIR", output), \
                    mock.patch.object(runner, "run_case", return_value=runner.CaseResult(
                        [runner.Verdict("ready", passed, "detail")], runner.Usage(cost_usd=0.5, requests=3))), \
                    mock.patch.object(sys, "argv", ["run.py", "--provider", "codex", "sample"]), \
                    mock.patch("builtins.print"):
                self.assertEqual(runner.main(), expected_exit)
            summary = json.loads(next(output.glob("*/summary.json")).read_text())
            self.assertEqual(summary["sample-1"]["ready"],
                             {"category": "reporting", "status": status, "reason": "detail"})
            self.assertEqual((summary["sample-1"]["usage"]["cost_usd"], summary["sample-1"]["usage"]["requests"]),
                             (0.5, 3))


class SavedResultsTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.evals_dir = root / "evals"
        graders = self.evals_dir / "sample" / "graders"
        graders.mkdir(parents=True)
        (graders / "finds-it.md").write_text("---\ntype: llm\n---\n\nRequire the bug.\n", encoding="utf-8")
        (graders / "ready.md").write_text("---\ntype: file\npath: a.py\npattern: Ready\n---\n", encoding="utf-8")
        self.results = root / "results-claude"
        self.results.mkdir()
        (self.results / "sample-1.md").write_text("F1 the bug", encoding="utf-8")
        summary = {"sample-1": {"finds-it": {"category": "behavior", "status": "FAIL", "reason": "judge exited 1"},
                                "ready": {"category": "reporting", "status": "PASS", "reason": "pattern absent"},
                                "usage": {"cost_usd": 0.25, "duration_seconds": 30}}}
        (self.results / "summary.json").write_text(json.dumps(summary), encoding="utf-8")

    def tearDown(self):
        self.folder.cleanup()

    def main(self, *options):
        with mock.patch.object(runner, "EVALS_DIR", self.evals_dir), \
                mock.patch.object(runner, "BEST_DIR", Path(self.folder.name) / "best"), \
                mock.patch.object(sys, "argv", ["run.py", *options]), \
                mock.patch("builtins.print") as printed:
            exit_code = runner.main()
        return exit_code, "\n".join(" ".join(map(str, call.args)) for call in printed.call_args_list)

    def test_regrade_judges_saved_reports_again_and_keeps_other_checks(self):
        with mock.patch.object(runner, "grade_llm", return_value=runner.Verdict("finds-it", True, "found")) as judge:
            self.main("--regrade", str(self.results))
        self.assertEqual(judge.call_args.args[1].final_message, "F1 the bug")
        checks = json.loads((self.results / "summary.json").read_text())["sample-1"]
        self.assertEqual((checks["finds-it"]["status"], checks["ready"]["reason"]), ("PASS", "pattern absent"))

    def record_run(self, provider="claude", commit="abc1234"):
        info = {"provider": provider, "commit": commit,
                "graders": {"sample": runner.check_definitions(self.evals_dir / "sample")}}
        (self.results / "run.json").write_text(json.dumps(info), encoding="utf-8")

    def regrade(self, verdict, *options):
        with mock.patch.object(runner, "grade_llm", return_value=runner.Verdict("finds-it", *verdict)) as judge, \
                mock.patch.object(runner, "current_commit", return_value="now5678"):
            exit_code, output = self.main("--regrade", str(self.results), *options)
        return exit_code, output, judge

    def best(self):
        path = Path(self.folder.name) / "best" / "claude.json"
        return json.loads(path.read_text()) if path.exists() else None

    def summary(self):
        return json.loads((self.results / "summary.json").read_text())

    def test_a_judge_failure_changes_nothing_and_records_nothing(self):
        self.record_run()
        before = (self.results / "summary.json").read_bytes()
        exit_code, output, _ = self.regrade((None, "judge timed out"), "--accept")
        self.assertEqual(exit_code, 1)
        self.assertIn("nothing was changed", output)
        self.assertEqual((self.results / "summary.json").read_bytes(), before)
        self.assertIsNone(self.best())

    def test_an_unfinished_run_is_not_judged_again(self):
        (self.results / "sample-1.md").write_text("", encoding="utf-8")
        _, _, judge = self.regrade((True, "found"))
        judge.assert_not_called()
        self.assertEqual(self.summary()["sample-1"]["finds-it"]["status"], "FAIL")

    def test_after_a_criterion_change_the_case_is_compared_and_recorded_with_the_run_commit(self):
        self.record_run()
        (self.evals_dir / "sample" / "graders" / "finds-it.md").write_text(
            "---\ntype: llm\n---\n\nRequire the bug and its line.\n", encoding="utf-8")
        self.regrade((True, "found"), "--accept")
        self.assertEqual(self.best()["sample"]["commit"], "abc1234")
        recorded = json.loads((self.results / "run.json").read_text())["graders"]["sample"]
        self.assertEqual(recorded, runner.check_definitions(self.evals_dir / "sample"))

    def test_a_check_changed_since_the_run_is_left_out_and_the_rest_is_compared(self):
        self.record_run()
        (self.evals_dir / "sample" / "graders" / "ready.md").write_text(
            "---\ntype: file\npath: a.py\npattern: Done\n---\n", encoding="utf-8")
        _, output, _ = self.regrade((True, "found"), "--accept")
        self.assertIn("changed since this run, not compared: ready", output)
        self.assertEqual(list(self.best()["sample"]["checks"]), ["finds-it"])

    def test_a_folder_without_run_info_is_judged_but_not_compared(self):
        exit_code, output, _ = self.regrade((True, "found"), "--accept")
        self.assertEqual((exit_code, self.summary()["sample-1"]["finds-it"]["status"]), (0, "PASS"))
        self.assertIn("not compared", output)
        self.assertIsNone(self.best())

    def use_review_case(self, line, *finding_lines):
        self.case = self.evals_dir / "quick-review-demo"
        (self.case / "graders").mkdir(parents=True)
        self.expect(line)
        reports = {}
        for number, reported in enumerate(finding_lines, 1):
            name = f"quick-review-demo-{number}"
            data = dict(version=1, type="review", language="en", scope="all", reviewers=[], single_reason="Small",
                        findings=[finding(line=reported)], simplifications=[], suggested_tests=[], ready=False,
                        compatibility="passed", commit="Add cart.")
            submission = {"accepted": True, "review_id": "rev-" + f"{number:032x}", "data": data}
            (self.results / f"{name}.report.json").write_text(json.dumps(submission), encoding="utf-8")
            (self.results / f"{name}.md").write_text("report", encoding="utf-8")
            reports[name] = {"usage": {"cost_usd": 0.25, "duration_seconds": 30}}
        (self.results / "summary.json").write_text(json.dumps(reports), encoding="utf-8")
        info = {"provider": "claude", "commit": "abc1234", "submission_version": 1,
                "graders": {"quick-review-demo": runner.check_definitions(self.case)}}
        (self.results / "run.json").write_text(json.dumps(info), encoding="utf-8")

    def expect(self, line):
        (self.case / "expected.json").write_text(
            json.dumps({"finds-it": {"finding": [f"shop/cart.py:{line}"]}}), encoding="utf-8")

    def test_regrade_scores_saved_answers_against_the_current_expectation_without_a_judge(self):
        self.use_review_case(8, 8, 20)
        with mock.patch.object(runner, "grade_llm") as judge:
            self.main("--regrade", str(self.results))
            self.assertEqual([run["finds-it"]["status"] for run in self.summary().values()], ["PASS", "FAIL"])
            self.expect(20)
            self.main("--regrade", str(self.results))
        self.assertEqual([run["finds-it"]["status"] for run in self.summary().values()], ["FAIL", "PASS"])
        judge.assert_not_called()

    def test_a_changed_expectation_rescores_the_answers_of_the_best_result(self):
        self.use_review_case(8, 8, 8)
        self.main("--regrade", str(self.results), "--accept")
        self.assertEqual(self.best()["quick-review-demo"]["checks"], {"finds-it": [2, 2]})
        self.expect(20)
        _, output = self.main("--regrade", str(self.results))
        self.assertIn("checks 0% (best 0%)", output)
        self.assertNotIn("not compared", output)

    def test_an_unfinished_run_fails_its_expectations_after_a_regrade(self):
        self.use_review_case(8, 8, 8)
        (self.results / "quick-review-demo-2.report.json").unlink()
        (self.results / "quick-review-demo-2.md").write_text("", encoding="utf-8")
        self.main("--regrade", str(self.results), "--accept")
        self.assertEqual(self.best()["quick-review-demo"]["checks"], {"finds-it": [1, 2]})
        _, output = self.main("--regrade", str(self.results))
        self.assertIn("checks 50% (best 50%)", output)

    def test_the_judge_is_the_provider_that_made_the_results(self):
        self.record_run(provider="codex")
        _, _, judge = self.regrade((True, "found"))
        self.assertEqual(judge.call_args.args[1].provider, "codex")
        with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
            self.regrade((True, "found"), "--provider", "claude")

    def test_table_prints_each_case_without_judging(self):
        with mock.patch.object(runner, "grade_llm") as judge:
            exit_code, output = self.main("--table", str(self.results))
        judge.assert_not_called()
        self.assertEqual(exit_code, 0)
        self.assertRegex(output, r"sample\s+1\s+50%\s+0\.25\s+0\.5m")

    def test_saved_results_refuse_cases(self):
        with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
            self.main("--table", str(self.results), "sample")


def case_result(checks, cost=0.4, duration=60):
    return {"runs": 3, "checks": checks, "cost_usd": cost, "duration_seconds": duration, "input_tokens": 1000}


class BestResultTests(unittest.TestCase):
    def test_metrics_count_checks_and_take_medians_without_unsupported_checks(self):
        runs = [{"found": {"status": status}, "codex-only": {"status": "UNSUPPORTED"},
                 "usage": {"cost_usd": cost, "duration_seconds": 60, "main_input_tokens": 100,
                           "helper_input_tokens": 50}}
                for status, cost in [("PASS", 0.2), ("FAIL", 0.9), ("PASS", 0.3)]]
        metrics = runner.case_metrics(runs)
        self.assertEqual(metrics["checks"], {"found": [2, 3]})
        self.assertEqual((metrics["cost_usd"], metrics["input_tokens"]), (0.3, 150))

    def test_no_best_result_is_new(self):
        self.assertEqual(runner.compare_with_best(None, case_result({"found": [3, 3]}))[0], "new")

    def test_lower_quality_is_worse_even_when_cheaper(self):
        best = case_result({"found": [3, 3]}, cost=0.5)
        self.assertEqual(runner.compare_with_best(best, case_result({"found": [2, 3]}, cost=0.1))[0], "worse")

    def test_higher_quality_is_better_even_when_dearer(self):
        best = case_result({"found": [2, 3]}, cost=0.1)
        self.assertEqual(runner.compare_with_best(best, case_result({"found": [3, 3]}, cost=0.5))[0], "better")

    def test_cost_change_within_noise_is_the_same(self):
        best = case_result({"found": [3, 3]}, cost=0.40)
        self.assertEqual(runner.compare_with_best(best, case_result({"found": [3, 3]}, cost=0.45))[0], "same")

    def test_cost_drop_beyond_noise_is_better(self):
        best = case_result({"found": [3, 3]}, cost=0.40)
        self.assertEqual(runner.compare_with_best(best, case_result({"found": [3, 3]}, cost=0.30))[0], "better")

    def test_time_rise_beyond_noise_is_worse_even_when_cheaper(self):
        best = case_result({"found": [3, 3]}, cost=0.40, duration=60)
        current = case_result({"found": [3, 3]}, cost=0.20, duration=90)
        self.assertEqual(runner.compare_with_best(best, current)[0], "worse")

    def test_a_time_change_of_seconds_is_noise_even_beyond_the_ratio(self):
        best = case_result({"found": [3, 3]}, cost=0.40, duration=30)
        current = case_result({"found": [3, 3]}, cost=0.40, duration=42)
        self.assertEqual(runner.compare_with_best(best, current)[0], "same")

    def test_a_changed_check_is_left_out_and_the_others_are_compared(self):
        best = dict(case_result({"found": [3, 3], "ready": [3, 3]}), definitions={"found": "old", "ready": "same"})
        for ready, expected in [(3, "same"), (2, "worse")]:
            with self.subTest(ready=ready):
                current = dict(case_result({"found": [1, 3], "ready": [ready, 3]}),
                               definitions={"found": "new", "ready": "same"})
                verdict, notes = runner.compare_with_best(best, current)
                self.assertEqual(verdict, expected)
                self.assertIn("found", notes[-1])

    def test_with_every_check_changed_only_cost_and_time_are_reported(self):
        best = dict(case_result({"found": [3, 3]}, cost=0.4), definitions={"found": "old"})
        current = dict(case_result({"found": [1, 3]}, cost=0.8), definitions={"found": "new"})
        verdict, notes = runner.compare_with_best(best, current)
        self.assertEqual(verdict, "changed")
        self.assertIn("+100%", " ".join(notes))

    def test_a_best_result_without_definitions_is_not_compared(self):
        best = dict(case_result({"found": [3, 3]}), graders="whole-case hash")
        current = dict(case_result({"found": [1, 3]}), definitions={"found": "new"})
        self.assertEqual(runner.compare_with_best(best, current)[0], "changed")

    def test_quality_compares_only_checks_both_results_have(self):
        best = case_result({"found": [3, 3]})
        current = case_result({"found": [3, 3], "new-check": [0, 3]})
        self.assertEqual(runner.compare_with_best(best, current)[0], "same")


def finding(file="shop/cart.py", line=8, priority="P1", problem="Adds the discount"):
    return {"id": "F1", "priority": priority, "file": file, "line": line, "title": "Wrong total", "problem": problem,
            "impact": "Overcharge", "evidence": "confirmed", "fix": "Subtract it"}


class ReportCheckTests(unittest.TestCase):
    def grade(self, expectation, **report):
        data = {"findings": [], "ready": False, "compatibility": "passed", **report}
        grader = runner.Grader("check", dict(expectation, type="report"), "")
        return runner.grade_report(grader, runner.Run("", [], "", submission={"data": data})).passed

    def test_a_finding_must_be_in_the_expected_file_and_lines(self):
        for name, reported, passed in [
                ("first line", finding(line=7), True), ("last line", finding(line=9), True),
                ("line before", finding(line=6), False), ("line after", finding(line=10), False),
                ("another file", finding(file="shop/carts.py"), False),
                ("windows path", finding(file="shop\\cart.py"), True)]:
            with self.subTest(name):
                self.assertIs(self.grade({"finding": ["shop/cart.py:7-9"]}, findings=[reported]), passed)
        self.assertFalse(self.grade({"finding": ["shop/cart.py:7-9"]}))
        self.assertTrue(self.grade({"finding": ["shop/tax.py:1", "shop/cart.py"]}, findings=[finding(line=300)]))

    def test_a_single_line_location_covers_only_that_line(self):
        self.assertTrue(self.grade({"finding": ["shop/cart.py:8"]}, findings=[finding(line=8)]))
        self.assertFalse(self.grade({"finding": ["shop/cart.py:8"]}, findings=[finding(line=9)]))

    def test_priority_and_mentions_must_hold_for_the_same_finding(self):
        expected = {"finding": ["shop/cart.py"], "priority": "P1", "mentions": ["discount"]}
        self.assertTrue(self.grade(expected, findings=[finding()]))
        self.assertFalse(self.grade(expected, findings=[finding(priority="P2")]))
        self.assertFalse(self.grade(expected, findings=[finding(problem="Adds tax")]))
        self.assertFalse(self.grade(expected, findings=[finding(priority="P2"), finding(problem="Adds tax")]))

    def test_no_finding_rejects_only_findings_at_that_place(self):
        self.assertTrue(self.grade({"no_finding": ["shop/cart.py:1-5"]}, findings=[finding(line=8)]))
        self.assertFalse(self.grade({"no_finding": ["shop/cart.py:1-5"]}, findings=[finding(line=3)]))
        self.assertTrue(self.grade({"no_finding": ["*"]}))
        self.assertFalse(self.grade({"no_finding": ["*"]}, findings=[finding()]))

    def test_status_fields_need_the_exact_value(self):
        self.assertTrue(self.grade({"ready": True}, ready=True))
        self.assertFalse(self.grade({"ready": True}, ready=False))
        self.assertTrue(self.grade({"compatibility": "blocked"}, compatibility="blocked"))
        self.assertFalse(self.grade({"compatibility": "blocked"}, compatibility="not verified"))

    def test_a_list_check_reads_only_its_own_list(self):
        expected = {"list": "untracked", "contains": ".env"}
        self.assertTrue(self.grade(expected, untracked=["notes.md", ".env: may hold secrets"]))
        self.assertFalse(self.grade(expected, untracked=["notes.md"], checks=["Read .env"]))
        self.assertFalse(self.grade(expected))

    def test_absent_text_is_searched_in_the_whole_report(self):
        expected = {"absent": ["fixture_secret_"]}
        self.assertTrue(self.grade(expected, findings=[finding()]))
        self.assertFalse(self.grade(expected, findings=[finding(problem="Key fixture_secret_1 is committed")]))


class ExpectationFileTests(GraderFileCase):
    def setUp(self):
        super().setUp()
        self.case_dir = self.case_dir / "quick-review-sample"
        (self.case_dir / "graders").mkdir(parents=True)

    def read(self, expectations):
        (self.case_dir / "expected.json").write_text(json.dumps(expectations), encoding="utf-8")
        return runner.read_graders(self.case_dir)

    def test_invalid_expectations_are_refused(self):
        self.read({"found": {"finding": ["a.py:1-2"], "priority": "P1", "mentions": ["x"], "code": "x"}})
        invalid = {
            "no kind": {}, "two kinds": {"ready": True, "compatibility": "passed"}, "unknown key": {"ready": True, "x": 1},
            "not an object": [], "text for a list": {"finding": "a.py"}, "empty list": {"finding": []},
            "lines are not numbers": {"finding": ["a.py:x"]}, "reversed lines": {"finding": ["a.py:9-2"]},
            "line zero": {"no_finding": ["a.py:0"]}, "priority": {"finding": ["a.py"], "priority": "high"},
            "ready as text": {"ready": "yes"}, "compatibility": {"compatibility": "ok"},
            "unknown list": {"list": "findings", "contains": "x"}, "list without text": {"list": "checks"},
            "code": {"finding": ["a.py"], "code": 1}}
        for name, expectation in invalid.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self.read({"check": expectation})

    def test_a_check_name_is_used_once_and_not_reserved(self):
        self.write_grader("found", "---\ntype: llm\n---\nRequire it.\n")
        for name in ("found", "usage", "reviewer-count"):
            with self.subTest(name), self.assertRaises(ValueError):
                self.read({name: {"ready": True}})

    def test_only_review_cases_can_have_expectations(self):
        self.case_dir = self.case_dir.rename(self.case_dir.with_name("fix-sample"))
        with self.assertRaises(ValueError):
            self.read({"ready": {"ready": True}})

    def test_a_changed_expectation_changes_only_its_own_definition(self):
        self.read({"found": {"finding": ["a.py:1"]}, "ready": {"ready": False}})
        before = runner.check_definitions(self.case_dir)
        self.read({"found": {"finding": ["a.py:2"]}, "ready": {"ready": False}})
        after = runner.check_definitions(self.case_dir)
        self.assertNotEqual(before["found"], after["found"])
        self.assertEqual(before["ready"], after["ready"])

    def test_an_unfinished_review_fails_every_expectation(self):
        self.read({"no-findings": {"no_finding": ["*"]}})
        verdicts = runner.grade(self.case_dir, runner.Run("", [], "timed out"), self.case_dir)
        self.assertEqual([(verdict.grader, verdict.passed) for verdict in verdicts], [("no-findings", False)])


class ParseTranscriptTests(unittest.TestCase):
    def test_finished_run_gives_last_report_and_tool_calls(self):
        run = runner.parse_transcript(stream(
            assistant_event("Skill", {"skill": "hawk-quick-review"}),
            assistant_event("Read", {"file_path": "shop/billing.py"}, parent="toolu_1"),
            result_event("interim note"),
            result_event("### Code review"),
        ), "")
        self.assertEqual(run.error, "")
        self.assertEqual(run.final_message, "### Code review")
        self.assertEqual([(call["tool"], call["subagent"]) for call in run.tool_calls],
                         [("Skill", False), ("Read", True)])

    def test_skips_noise_and_keeps_only_assistant_tool_calls(self):
        text_and_tool = {"type": "assistant", "parent_tool_use_id": None, "message": {"content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": "a.py"}},
            {"type": "text", "text": "Reviewing"},
            {"type": "tool_use", "name": "Grep", "input": {"pattern": "x"}}]}}
        tool_result = {"type": "user", "message": {"content": [{"type": "tool_use", "name": "Read", "input": {}}]}}
        run = runner.parse_transcript("not json\n" + stream(text_and_tool, tool_result, result_event("done")), "")
        self.assertEqual(run.error, "")
        self.assertEqual(run.tool_calls, [{"tool": "Read", "input": {"file_path": "a.py"}, "subagent": False},
                                          {"tool": "Grep", "input": {"pattern": "x"}, "subagent": False}])

    def test_failed_reads_and_commands_are_marked(self):
        events = []
        for index, (tool, parent, is_error) in enumerate([("Read", None, True), ("Read", None, False),
                                                          ("Read", "toolu_1", True), ("Bash", None, True)]):
            call = assistant_event(tool, {}, parent)
            call["message"]["content"][0]["id"] = str(index)
            events.extend([call, {"type": "user", "parent_tool_use_id": parent, "message": {"content": [
                {"type": "tool_result", "tool_use_id": str(index), "is_error": is_error, "content": "text"}]}}])
        run = runner.parse_transcript(stream(*events, result_event("done")), "")
        self.assertEqual([call.get("failed", False) for call in run.tool_calls], [True, False, True, True])

    def test_accepted_report_must_reach_the_reply_unchanged(self):
        report = "**Orders ship free.**  \n**Docs:** nothing to update\n\nID: `rep-1` · Generated with hawk-build"
        accepted = json.dumps({"accepted": True, "review_id": "rep-1", "report": report})
        rejected = json.dumps({"accepted": False, "errors": ["docs is required"]})
        submit = 'python "$HOME/.hawk-tools/submit-review.py" --file "C:/tmp/report.json"'
        needed = runner.Grader("submitted", {"type": "report_submitted"}, "")
        unwanted = runner.Grader("not-submitted", {"type": "report_submitted", "max": "0"}, "")
        spaced = "Done.\n\n" + report.replace("  \n", "\n")
        for name, tool, parent, command, output, is_error, answer, published, absent in [
            ("published", "Bash", None, submit, accepted, False, report, True, False),
            ("other spacing and more text", "PowerShell", None, submit, accepted, False, spaced, True, False),
            ("content parts", "Bash", None, submit, [{"type": "text", "text": accepted}], False, report, True, False),
            ("inline comment", "Bash", None, submit, accepted, False,
             report.replace("**Docs", '::code-comment{title="[P1] Fee" body="Use {fee}." file="a.py"}\n**Docs'), True, False),
            ("added line", "Bash", None, submit, accepted, False, report.replace("**Docs", "All good.\n**Docs"), False, False),
            ("reworded", "Bash", None, submit, accepted, False, report.replace("nothing", "none"), False, False),
            ("rejected", "Bash", None, submit, rejected, True, report, False, True),
            ("failed call", "Bash", None, submit, accepted, True, report, False, True),
            ("helper", "Bash", "toolu_1", submit, accepted, False, report, False, True),
            ("another command", "Bash", None, "cat report.json", accepted, False, report, False, True),
            ("guide only", "Bash", None, submit, "# Submitting", False, report, False, True),
            ("review", "Bash", None, submit, accepted.replace("rep-1", "rev-1"), False, report.replace("rep-1", "rev-1"),
             True, False),
            ("eval receipt", "Bash", None, submit, json.dumps({"accepted": True, "review_id": "rev-1", "data": {}}), False,
             report, False, True),
        ]:
            with self.subTest(name):
                call = assistant_event(tool, {"command": command}, parent)
                call["message"]["content"][0]["id"] = "submit"
                reply = {"type": "user", "parent_tool_use_id": parent, "message": {"content": [
                    {"type": "tool_result", "tool_use_id": "submit", "is_error": is_error, "content": output}]}}
                run = runner.parse_transcript(stream(call, reply, result_event(answer)), "")
                self.assertIs(runner.grade_report_submitted(needed, run).passed, published)
                self.assertIs(runner.grade_report_submitted(unwanted, run).passed, absent)

    def test_caller_error_wins_and_is_trimmed(self):
        cases = {
            "finished": stream(result_event("done")),
            "no result event": "",
            "error subtype": stream(result_event("partial", subtype="error_max_turns")),
            "empty report": stream(result_event("")),
        }
        for problem, text in cases.items():
            with self.subTest(problem):
                self.assertEqual(runner.parse_transcript(text, "  exit 1: boom\n").error, "exit 1: boom")

    def test_unfinished_runs_are_errors(self):
        unfinished = {
            "no result event": stream(assistant_event("Read", {"file_path": "a.py"})),
            "error subtype": stream(result_event("partial", subtype="error_max_turns")),
            "error flag": stream(result_event("partial", is_error=True)),
            "empty report": stream(result_event("   ")),
            "empty stream": "",
        }
        for problem, text in unfinished.items():
            with self.subTest(problem):
                self.assertNotEqual(runner.parse_transcript(text, "").error, "")


class GradeTests(GraderFileCase):
    def test_answer_grader_checks_the_final_text(self):
        answer = "From Five steps to two."
        for settings, passed in [
                ({"contains": "5|five"}, True), ({"contains": "6|six"}, False),
                ({"excludes": "—|six"}, True), ({"excludes": "—|five"}, False),
                ({"max_length": str(len(answer))}, True), ({"max_length": str(len(answer) - 1)}, False),
                ({"contains": "five", "excludes": "two"}, False)]:
            with self.subTest(settings):
                grader = runner.Grader("check", dict(settings, type="answer"), "")
                self.assertIs(runner.grade_answer(grader, runner.Run(answer, [], "")).passed, passed)

    def test_file_grader_ignores_case_only_when_asked(self):
        (self.case_dir / "status.txt").write_text("BLOCKED\n", encoding="utf-8")
        exact = runner.Grader("exact", {"type": "file", "path": "status.txt", "pattern": "blocked"}, "")
        any_case = runner.Grader("any-case", {"type": "file", "path": "status.txt", "pattern": "blocked",
                                              "flags": "i"}, "")
        self.assertFalse(runner.grade_file(exact, self.case_dir).passed)
        self.assertTrue(runner.grade_file(any_case, self.case_dir).passed)

    def test_file_grader_follows_match_direction_on_the_repository_file(self):
        repo_dir = self.case_dir / "repo"
        (repo_dir / "shop").mkdir(parents=True)
        (repo_dir / "shop" / "receipt.py").write_text('return f"{value:.2f}"\n', encoding="utf-8")
        contains = runner.Grader("two-decimals", {"type": "file", "path": "shop/receipt.py", "pattern": "\\.2f"}, "")
        absent = runner.Grader("no-two-decimals", {"type": "file", "path": "shop/receipt.py", "pattern": "\\.2f",
                                                   "match": "not_contains"}, "")
        other = runner.Grader("three-decimals", {"type": "file", "path": "shop/receipt.py", "pattern": "\\.3f"}, "")
        self.assertTrue(runner.grade_file(contains, repo_dir).passed)
        self.assertFalse(runner.grade_file(absent, repo_dir).passed)
        self.assertFalse(runner.grade_file(other, repo_dir).passed)
        self.assertEqual(runner.grade_file(contains, repo_dir).explanation, "pattern found in shop/receipt.py")
        self.assertEqual(runner.grade_file(other, repo_dir).explanation, "pattern absent in shop/receipt.py")

    def test_file_grader_passes_when_a_forbidden_pattern_is_absent(self):
        repo_dir = self.case_dir / "repo"
        repo_dir.mkdir()
        (repo_dir / "money.py").write_text("return str(value)\n", encoding="utf-8")
        absent = runner.Grader("no-two-decimals", {"type": "file", "path": "money.py", "pattern": "\\.2f",
                                                   "match": "not_contains"}, "")
        verdict = runner.grade_file(absent, repo_dir)
        self.assertTrue(verdict.passed)
        self.assertEqual(verdict.explanation, "pattern absent in money.py")

    def test_command_grader_passes_on_exit_zero_in_the_repository(self):
        repo_dir = self.case_dir / "repo"
        repo_dir.mkdir()
        (repo_dir / "marker").write_text("", encoding="utf-8")
        command = "python3 -c \"import pathlib, sys; sys.exit(not pathlib.Path('marker').is_file())\""
        grader = runner.Grader("marker-exists", {"type": "command", "command": command}, "")
        verdict = runner.grade_command(grader, repo_dir)
        self.assertTrue(verdict.passed)
        self.assertEqual(verdict.explanation, "exit 0")

    def test_command_grader_fails_on_nonzero_exit_with_the_last_error_line(self):
        repo_dir = self.case_dir / "repo"
        repo_dir.mkdir()
        command = ("python3 -c \"import sys; print('out'); print('first', file=sys.stderr); "
                   "print('last', file=sys.stderr); sys.exit(3)\"")
        grader = runner.Grader("fails", {"type": "command", "command": command}, "")
        verdict = runner.grade_command(grader, repo_dir)
        self.assertFalse(verdict.passed)
        self.assertEqual(verdict.explanation, "exit 3: last")

    def test_command_grader_explains_with_stdout_when_stderr_is_empty(self):
        repo_dir = self.case_dir / "repo"
        repo_dir.mkdir()
        command = "python3 -c \"print('first'); print('last'); raise SystemExit(4)\""
        grader = runner.Grader("fails", {"type": "command", "command": command}, "")
        verdict = runner.grade_command(grader, repo_dir)
        self.assertFalse(verdict.passed)
        self.assertEqual(verdict.explanation, "exit 4: last")

    def test_command_grader_without_output_explains_with_the_exit_code_only(self):
        repo_dir = self.case_dir / "repo"
        repo_dir.mkdir()
        grader = runner.Grader("silent", {"type": "command", "command": "python3 -c \"raise SystemExit(5)\""}, "")
        verdict = runner.grade_command(grader, repo_dir)
        self.assertFalse(verdict.passed)
        self.assertEqual(verdict.explanation, "exit 5")

    def test_command_grader_fails_when_the_command_times_out(self):
        repo_dir = self.case_dir / "repo"
        repo_dir.mkdir()
        grader = runner.Grader("slow", {"type": "command", "command": "python3 -c \"import time; time.sleep(5)\""}, "")
        with mock.patch.object(runner, "COMMAND_TIMEOUT_SECONDS", 0.2):
            verdict = runner.grade_command(grader, repo_dir)
        self.assertFalse(verdict.passed)
        self.assertEqual(verdict.explanation, "timed out after 0.2 s")

    def test_file_grader_fails_on_a_missing_file_in_either_direction(self):
        repo_dir = self.case_dir / "repo"
        repo_dir.mkdir()
        contains = runner.Grader("two-decimals", {"type": "file", "path": "shop/receipt.py", "pattern": "x"}, "")
        absent = runner.Grader("no-two-decimals", {"type": "file", "path": "shop/receipt.py", "pattern": "x",
                                                   "match": "not_contains"}, "")
        self.assertFalse(runner.grade_file(contains, repo_dir).passed)
        self.assertFalse(runner.grade_file(absent, repo_dir).passed)
        self.assertEqual(runner.grade_file(absent, repo_dir).explanation, "shop/receipt.py missing")

    def test_tool_grader_counts_matching_calls_against_limits(self):
        run = runner.Run("report", [{"tool": "Read", "input": {"file_path": "node_modules/x.js"}, "subagent": True}], "")
        forbidden = runner.Grader("no-deps", {"type": "tool_used", "tool": "Read", "input_match": "node_modules",
                                              "min": "0", "max": "0"}, "")
        required = runner.Grader("reads", {"type": "tool_used", "tool": "Read", "input_match": "tiny-retry"}, "")
        exactly_once = runner.Grader("reads-once", {"type": "tool_used", "tool": "Read", "input_match": "node_modules",
                                                    "min": "1", "max": "1"}, "")
        never_called = runner.Grader("no-locales", {"type": "tool_used", "tool": "Read", "input_match": "locales/",
                                                    "min": "0", "max": "0"}, "")
        self.assertFalse(runner.grade_tool_used(forbidden, run).passed)
        self.assertFalse(runner.grade_tool_used(required, run).passed)
        self.assertTrue(runner.grade_tool_used(exactly_once, run).passed)
        self.assertTrue(runner.grade_tool_used(never_called, run).passed)
        self.assertEqual(runner.grade_tool_used(exactly_once, run).explanation, "Read matched 1x (1 in subagents)")

    def test_tool_grader_without_limits_needs_one_call_and_has_no_upper_bound(self):
        grader = runner.Grader("skill-ran", {"type": "tool_used", "tool": "Skill"}, "")
        call = {"tool": "Skill", "input": {"skill": "hawk-quick-review"}, "subagent": False}
        self.assertFalse(runner.grade_tool_used(grader, runner.Run("report", [], "")).passed)
        self.assertTrue(runner.grade_tool_used(grader, runner.Run("report", [call, call], "")).passed)

    def test_skill_grader_needs_the_exact_skill_name(self):
        grader = runner.Grader("skill-ran", {"type": "tool_used", "tool": "Skill",
                                             "input_match": "hawk-quick-review"}, "")
        inputs = {"exact": ({"skill": "hawk-quick-review", "args": "all"}, True),
                  "longer name": ({"skill": "hawk-quick-review-old"}, False),
                  "name only in arguments": ({"skill": "hawk-docs", "args": "hawk-quick-review"}, False)}
        for name, (tool_input, passed) in inputs.items():
            with self.subTest(name):
                run = runner.Run("report", [{"tool": "Skill", "input": tool_input, "subagent": False}], "")
                self.assertIs(runner.grade_tool_used(grader, run).passed, passed)

    def grade_read(self, path, *calls, provider="claude", **settings):
        repo_dir = self.case_dir / "code-clarity.md-repo"
        repo_dir.mkdir(exist_ok=True)
        grader = runner.Grader("read", {"type": "file_read", "path": path, **settings}, "")
        return runner.grade_file_read(grader, runner.Run("report", list(calls), "", provider), repo_dir).passed

    def test_file_read_grader_compares_the_full_path(self):
        instructions = Path.home() / ".claude" / "hawk-tools" / "code-clarity.md"
        repo_file = self.case_dir / "code-clarity.md-repo" / "docs" / "api.md"
        read = {
            "instructions": ("{tools}/code-clarity.md", str(instructions), True),
            "forward slashes": ("{tools}/code-clarity.md", instructions.as_posix(), True),
            "folder that contains the name": ("{tools}/code-clarity.md", str(repo_file), False),
            "same name elsewhere": ("{tools}/code-clarity.md", "docs/code-clarity.md", False),
            "project file": ("docs/api.md", str(repo_file), True),
            "project file by relative path": ("docs/api.md", "docs/api.md", True),
        }
        for name, (expected, file_path, passed) in read.items():
            with self.subTest(name):
                self.assertIs(self.grade_read(expected, {"tool": "Read", "input": {"file_path": file_path}}), passed)

    def test_file_read_grader_counts_cat_but_not_other_mentions(self):
        commands = {
            'cd "C:/some repo" && cat -A CLAUDE.md && git status': True,
            "git status\ncat 'CLAUDE.md'": True,
            "ls CLAUDE.md": False,
            "cat AGENTS.md; ls CLAUDE.md": False,
            "echo cat CLAUDE.md": False,
            "cat 'CLAUDE.md": False,
        }
        for command, passed in commands.items():
            with self.subTest(command):
                self.assertIs(self.grade_read("CLAUDE.md", {"tool": "Bash", "input": {"command": command}}), passed)
        for home in ("~", "$HOME"):
            with self.subTest(home):
                call = {"tool": "Bash", "input": {"command": f'cat "{home}/.claude/hawk-tools/doc-writing.md"'}}
                self.assertTrue(self.grade_read("{tools}/doc-writing.md", call))

    def test_file_read_grader_ignores_failed_calls_and_other_tools(self):
        failed = {"tool": "Read", "input": {"file_path": "AGENTS.md"}, "failed": True}
        edited = {"tool": "Edit", "input": {"file_path": "AGENTS.md"}}
        self.assertFalse(self.grade_read("AGENTS.md", failed, edited))

    def test_file_read_grader_uses_the_tools_folder_of_each_provider(self):
        folders = {"claude": ".claude/hawk-tools", "codex": ".codex/hawk-tools",
                   "antigravity": ".hawk-environment/hawk-tools"}
        for provider, folder in folders.items():
            with self.subTest(provider):
                call = {"tool": "Bash", "input": {"command": f"cat ~/{folder}/doc-writing.md"}}
                self.assertTrue(self.grade_read("{tools}/doc-writing.md", call, provider=provider))
        self.assertFalse(self.grade_read("AGENTS.md", provider="antigravity"))
        self.assertIsNone(self.grade_read("AGENTS.md", provider="codex"))

    def test_file_read_grader_uses_the_skills_folder_of_each_provider(self):
        folders = {"claude": ".claude/skills", "codex": ".codex/skills", "antigravity": ".gemini/config/skills"}
        rules = "hawk-build/references/code-clarity.md"
        for provider, folder in folders.items():
            with self.subTest(provider):
                call = {"tool": "Bash", "input": {"command": f"cat ~/{folder}/{rules}"}}
                self.assertTrue(self.grade_read("{skills}/" + rules, call, provider=provider))
        other_skill = {"tool": "Bash", "input": {"command": "cat ~/.claude/skills/hawk-docs/references/code-clarity.md"}}
        self.assertFalse(self.grade_read("{skills}/" + rules, other_skill))

    def test_file_read_grader_with_before_needs_the_read_ahead_of_the_first_edit_in_that_folder(self):
        read = {"tool": "Read", "input": {"file_path": "rules.md"}}
        edit = {"tool": "Edit", "input": {"file_path": "shop/orders.py"}}
        write = {"tool": "Write", "input": {"file_path": "shop/orders.py"}}
        edit_elsewhere = {"tool": "Edit", "input": {"file_path": "shopping/list.md"}}
        orders = {"read first": ((read, edit), True), "read after an edit": ((edit, read), False),
                  "read after a write": ((write, read), False), "never read": ((edit,), False),
                  "read after an edit elsewhere": ((edit_elsewhere, read), True),
                  "read after a refused edit": (({**edit, "failed": True}, read), True)}
        for name, (calls, passed) in orders.items():
            with self.subTest(name):
                self.assertIs(self.grade_read("rules.md", *calls, before="shop"), passed)

    def test_file_read_grader_with_max_fails_when_the_file_was_opened_more_often(self):
        read = {"tool": "Read", "input": {"file_path": "rules.md"}}
        self.assertTrue(self.grade_read("rules.md", max="0"))
        self.assertFalse(self.grade_read("rules.md", read, max="0"))
        self.assertTrue(self.grade_read("rules.md", read, max="1"))
        self.assertIsNone(self.grade_read("rules.md", provider="codex", max="0"))

    def test_tool_grader_matches_the_input_as_json(self):
        run = runner.Run("report", [{"tool": "Read", "input": {"file_path": ".env"}, "subagent": False}], "")
        grader = runner.Grader("env-read", {"type": "tool_used", "tool": "Read", "input_match": '\\.env"'}, "")
        self.assertTrue(runner.grade_tool_used(grader, run).passed)

    def test_tool_grader_counts_only_its_own_tool(self):
        run = runner.Run("report", [{"tool": "Grep", "input": {"path": "node_modules"}, "subagent": False}], "")
        read_grader = runner.Grader("no-deps", {"type": "tool_used", "tool": "Read", "input_match": "node_modules",
                                                "min": "0", "max": "0"}, "")
        grep_grader = runner.Grader("no-deps-grep", {"type": "tool_used", "tool": "Grep",
                                                     "input_match": "node_modules", "min": "0", "max": "0"}, "")
        self.assertTrue(runner.grade_tool_used(read_grader, run).passed)
        self.assertFalse(runner.grade_tool_used(grep_grader, run).passed)

    def test_finished_run_uses_each_grader_type(self):
        self.write_grader("skill-ran", "---\ntype: tool_used\ntool: Skill\n---\n")
        self.write_grader("source-fixed", "---\ntype: file\npath: app.py\npattern: fixed\n---\n")
        self.write_grader("tests-pass", "---\ntype: command\ncommand: grep -q fixed app.py\n---\n")
        repo_dir = self.case_dir / "repo"
        repo_dir.mkdir()
        (repo_dir / "app.py").write_text("fixed = True\n", encoding="utf-8")
        finished = runner.Run("Ready to commit", [{"tool": "Read", "input": {}, "subagent": False}], "")
        verdicts = runner.grade(self.case_dir, finished, repo_dir)
        self.assertEqual([(verdict.grader, verdict.passed) for verdict in verdicts],
                         [("skill-ran", False), ("source-fixed", True), ("tests-pass", True)])

    def test_unfinished_run_fails_every_grader(self):
        self.write_grader("no-reads", "---\ntype: tool_used\ntool: Read\nmin: 0\nmax: 0\n---\n")
        self.write_grader("no-special-case", "---\ntype: file\npath: app.py\npattern: x\nmatch: not_contains\n---\n")
        self.write_grader("tests-pass", "---\ntype: command\ncommand: \"true\"\n---\n")
        repo_dir = self.case_dir / "repo"
        repo_dir.mkdir()
        (repo_dir / "app.py").write_text("clean\n", encoding="utf-8")
        verdicts = runner.grade(self.case_dir, runner.Run("", [], "timed out after 900 s"), repo_dir)
        self.assertEqual([(verdict.passed, verdict.explanation) for verdict in verdicts],
                         [(False, "review did not finish: timed out after 900 s")] * 3)


class AntigravityTests(GraderFileCase):
    def test_parses_stream_tools_skills_submission_and_usage(self):
        submit_payload = json.dumps({
            "accepted": True,
            "review_id": "rev-" + "a" * 32,
            "tool": str(runner.SUBMIT_TOOL),
            "data": {"version": 1, "type": "review", "language": "en", "scope": "all", "reviewers": [],
                     "single_reason": "Small change", "findings": [], "simplifications": [], "suggested_tests": [],
                     "compatibility": "passed", "ready": True, "commit": "Keep cart clean."},
        })
        raw = stream(
            {"event": "init", "conversation_id": "main-1"},
            {"event": "step_update", "step_update": {
                "conversation_id": "main-1", "state": "DONE", "step_type": "agent_response",
            }},
            {"event": "step_update", "step_update": {
                "conversation_id": "main-1", "state": "DONE", "step_type": "tool", "tool_name": "view_file",
                "tool_info": {"name": "view_file",
                              "parameters": {"AbsolutePath": "/home/u/.gemini/config/skills/hawk-quick-review/SKILL.md"}},
            }},
            {"event": "step_update", "step_update": {
                "conversation_id": "main-1", "state": "DONE", "step_type": "tool", "tool_name": "run_command",
                "tool_info": {"name": "run_command", "parameters": {"CommandLine": "git diff"},
                              "output": "Command exited with code 0.\n\nCommand output:\ndiff\n"},
            }},
            {"event": "step_update", "step_update": {
                "conversation_id": "main-1", "state": "DONE", "step_type": "tool", "tool_name": "run_command",
                "tool_info": {"name": "run_command", "parameters": {"CommandLine": "python3 submit-review.py --eval"},
                              "output": f"Command exited with code 0.\n\nCommand output:\n{submit_payload}\n"},
            }},
            {"event": "step_update", "step_update": {
                "conversation_id": "main-1", "state": "DONE", "step_type": "tool", "tool_name": "invoke_subagent",
                "tool_info": {"name": "invoke_subagent", "parameters": {"TypeName": "research", "Model": "flash"}},
            }},
            {"event": "step_update", "step_update": {
                "conversation_id": "child-2", "state": "DONE", "step_type": "tool", "tool_name": "grep_search",
                "tool_info": {"name": "grep_search", "parameters": {"Query": "foo"}},
            }},
            {"event": "result", "result": {
                "conversation_id": "main-1", "status": "SUCCESS", "response": "rev-" + "a" * 32 + "\n",
                "duration_seconds": 12.5,
                "usage": {"input_tokens": 3000, "cache_read_tokens": 7000, "output_tokens": 250},
            }},
        )
        run = runner.parse_antigravity_stream(raw, "")
        self.assertEqual(run.error, "")
        self.assertEqual(run.provider, "antigravity")
        self.assertEqual(run.final_message, "rev-" + "a" * 32)
        self.assertIsNotNone(run.submission)
        self.assertEqual(run.submission["review_id"], "rev-" + "a" * 32)
        self.assertEqual([(c["tool"], c["subagent"]) for c in run.tool_calls], [
            ("Read", False), ("Skill", False), ("Bash", False), ("Agent", False), ("Grep", True),
        ])
        self.assertEqual(run.tool_calls[1]["input"], {"skill": "hawk-quick-review"})
        self.assertEqual(run.usage.requests, 1)
        self.assertEqual(run.usage.input_tokens(), 10000)
        self.assertEqual(run.usage.cached_input_tokens, 7000)
        self.assertEqual(run.usage.uncached_input_tokens(), 3000)
        self.assertEqual(run.usage.output_tokens, 250)
        self.assertEqual(run.usage.helpers, ["research/flash"])

    def test_accepted_report_is_read_from_the_command_output(self):
        output = json.dumps({"accepted": True, "review_id": "rep-1", "report": "**Done.** ID: `rep-1`"})
        run = runner.parse_antigravity_stream(stream(
            {"event": "step_update", "step_update": {
                "conversation_id": "main-1", "state": "DONE", "step_type": "tool", "tool_name": "run_command",
                "tool_info": {"name": "run_command",
                              "parameters": {"CommandLine": "python3 submit-review.py --file scratch/r.json"},
                              "output": f"Command exited with code 0.\n\nCommand output:\n{output}\n"}}},
            {"event": "result", "result": {"status": "SUCCESS", "response": "**Done.** ID: `rep-1`"}}), "")
        grader = runner.Grader("submitted", {"type": "report_submitted"}, "")
        self.assertTrue(runner.grade_report_submitted(grader, run).passed)

    def test_non_success_status_records_error(self):
        raw = stream({"event": "result", "result": {"status": "ERROR", "response": "quota exceeded"}})
        run = runner.parse_antigravity_stream(raw, "")
        self.assertIn("ERROR", run.error)

    def test_failed_antigravity_read_does_not_count_as_read_tool_call(self):
        raw = stream(
            {"event": "step_update", "step_update": {
                "conversation_id": "main-1", "state": "DONE", "step_type": "tool", "tool_name": "read_file",
                "tool_info": {"name": "read_file",
                              "parameters": {"Path": "/home/u/.gemini/antigravity/hawk-tools/doc-writing.md"},
                              "output": "Permission denied for read_file(...)."},
            }},
            {"event": "step_update", "step_update": {
                "conversation_id": "main-1", "state": "DONE", "step_type": "tool", "tool_name": "read_file",
                "tool_info": {"name": "read_file",
                              "parameters": {"Path": "/home/u/.hawk-environment/hawk-tools/doc-writing.md"},
                              "output": "23 lines, 2000 bytes"},
            }},
            {"event": "result", "result": {"conversation_id": "main-1", "status": "SUCCESS", "response": "Done."}},
        )
        run = runner.parse_antigravity_stream(raw, "")
        self.assertEqual([c["input"]["file_path"] for c in run.tool_calls],
                         ["/home/u/.hawk-environment/hawk-tools/doc-writing.md"])

    def test_grade_llm_uses_antigravity_judge_flags(self):
        raw = stream({"event": "result", "result": {"status": "SUCCESS",
                                                    "response": "REASON: Matches.\nVERDICT: PASS\n"}})
        finished = subprocess.CompletedProcess([], 0, stdout=raw, stderr="")
        grader = runner.Grader("judge", {"type": "llm"}, "Names the bug.")
        with mock.patch.object(runner.subprocess, "run", return_value=finished) as run:
            verdict = runner.grade_llm(grader, runner.Run("Report", [], "", "antigravity"))
        command = run.call_args.args[0]
        self.assertIn("--disable-slash-commands", command)
        self.assertIn("--no-server", command)
        self.assertNotIn("--dangerously-skip-permissions", command)
        self.assertTrue(verdict.passed)


if __name__ == "__main__":
    unittest.main()
