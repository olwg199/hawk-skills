"""Tests for the eval runner evals/run.py on canned input, without running claude: python3 -m unittest discover -s tests"""
import importlib.util
import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

EVALS_DIR = Path(__file__).resolve().parents[1] / "evals"
SPEC = importlib.util.spec_from_file_location("eval_runner", EVALS_DIR / "run.py")
runner = importlib.util.module_from_spec(SPEC)
sys.modules["eval_runner"] = runner
SPEC.loader.exec_module(runner)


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
                path = self.write_grader("value", f"---\ntype: regex\n{line}\n---\n")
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
            "no frontmatter": "type: regex\npattern: x\n",
            "unknown type": "---\ntype: guess\n---\n",
            "regex without pattern": "---\ntype: regex\n---\n",
            "tool grader without tool": "---\ntype: tool_used\n---\n",
            "invalid pattern": "---\ntype: regex\npattern: '(unclosed'\n---\n",
            "invalid input match": "---\ntype: tool_used\ntool: Read\ninput_match: '(unclosed'\n---\n",
            "unknown match": "---\ntype: regex\npattern: x\nmatch: not-contains\n---\n",
            "min not a number": "---\ntype: tool_used\ntool: Read\nmin: x\n---\n",
            "max not a number": "---\ntype: tool_used\ntool: Read\nmax: x\n---\n",
            "llm without criteria": "---\ntype: llm\n---\n",
        }
        for problem, text in broken.items():
            with self.subTest(problem):
                path = self.write_grader("broken", text)
                with self.assertRaises(ValueError):
                    runner.read_grader(path)

    def test_reads_only_markdown_files_in_graders_folder(self):
        self.write_grader("ready", "---\ntype: regex\npattern: Ready\n---\n")
        (self.case_dir / "graders" / "notes.txt").write_text("scratch", encoding="utf-8")
        self.assertEqual([grader.name for grader in runner.read_graders(self.case_dir)], ["ready"])

    def test_every_eval_case_has_loadable_graders(self):
        for case_dir in sorted(EVALS_DIR.glob("*/")):
            if not (case_dir / "scaffold.sh").exists():
                continue
            with self.subTest(case_dir.name):
                self.assertTrue(runner.read_graders(case_dir))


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
    def test_regex_grader_follows_match_direction(self):
        ready = runner.Run("Ready to commit from review perspective.", [], "")
        not_ready = runner.Run("F1 blocks the commit.", [], "")
        contains = runner.Grader("ready", {"type": "regex", "pattern": "Ready to commit"}, "")
        absent = runner.Grader("no-ready", {"type": "regex", "pattern": "Ready to commit",
                                            "match": "not_contains"}, "")
        self.assertTrue(runner.grade_regex(contains, ready).passed)
        self.assertFalse(runner.grade_regex(absent, ready).passed)
        self.assertFalse(runner.grade_regex(contains, not_ready).passed)
        self.assertTrue(runner.grade_regex(absent, not_ready).passed)
        self.assertEqual(runner.grade_regex(contains, ready).explanation, "pattern found")
        self.assertEqual(runner.grade_regex(contains, not_ready).explanation, "pattern absent")

    def test_regex_grader_ignores_case_only_when_asked(self):
        run = runner.Run("Compatibility: BLOCKED", [], "")
        exact = runner.Grader("exact", {"type": "regex", "pattern": "blocked"}, "")
        any_case = runner.Grader("any-case", {"type": "regex", "pattern": "blocked", "flags": "i"}, "")
        self.assertFalse(runner.grade_regex(exact, run).passed)
        self.assertTrue(runner.grade_regex(any_case, run).passed)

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
        self.write_grader("ready", "---\ntype: regex\npattern: Ready\n---\n")
        self.write_grader("skill-ran", "---\ntype: tool_used\ntool: Skill\n---\n")
        finished = runner.Run("Ready to commit", [{"tool": "Read", "input": {}, "subagent": False}], "")
        verdicts = runner.grade(self.case_dir, finished)
        self.assertEqual([(verdict.grader, verdict.passed) for verdict in verdicts],
                         [("ready", True), ("skill-ran", False)])

    def test_unfinished_run_fails_every_grader(self):
        self.write_grader("absent", "---\ntype: regex\npattern: Ready\nmatch: not_contains\n---\n")
        self.write_grader("no-reads", "---\ntype: tool_used\ntool: Read\nmin: 0\nmax: 0\n---\n")
        verdicts = runner.grade(self.case_dir, runner.Run("", [], "timed out after 900 s"))
        self.assertEqual([(verdict.passed, verdict.explanation) for verdict in verdicts],
                         [(False, "review did not finish: timed out after 900 s")] * 2)


if __name__ == "__main__":
    unittest.main()
