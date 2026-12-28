import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


TOOL = Path(__file__).resolve().parents[1] / "tools" / "submit-review.py"


def review():
    return dict(version=1, type="review", language="en", scope="all", reviewers=[],
                single_reason="One local edit", ready=True, compatibility="passed",
                findings=[], simplifications=[], suggested_tests=[], commit="Add an item.")


def finding():
    return dict(id="F1", priority="P1", file="src/main.py", line=9, title="Wrong total",
                problem="A discount increases the total.", impact="Overcharge", evidence="confirmed",
                fix="Subtract the discount.")


class SubmitTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        self.env = dict(os.environ, TMPDIR=temp.name, TEMP=temp.name, TMP=temp.name)

    def start(self):
        proc = subprocess.run([sys.executable, str(TOOL), "--start"], cwd=self.project, env=self.env,
                              stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", check=True)
        return proc.stdout

    def start_number(self):
        return self.start().splitlines()[-1].removeprefix("Start number: ")

    def submit(self, value, *args, ok=True, number=None):
        raw = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        number = self.start_number() if number is None else number
        proc = subprocess.run([sys.executable, str(TOOL), "--start-number", number, *args], cwd=self.project,
                              env=self.env, input=raw, capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stderr + proc.stdout)
        result = json.loads(proc.stdout)
        self.assertIs(result["accepted"], ok)
        return result

    def test_file_input_is_read_only_from_outside_the_project(self):
        outside = self.root / "review.json"
        outside.write_bytes(json.dumps(review()).encode("utf-8"))
        self.assertIn("Ready to commit", self.submit("", "--file", str(outside))["report"])
        inside = self.project / "review.json"
        inside.write_bytes(json.dumps(review()).encode("utf-8"))
        errors = self.submit("", "--file", str(inside), ok=False)["errors"]
        self.assertIn("outside the project", " ".join(errors))

    def test_guide_shows_only_the_requested_format_without_submitting(self):
        for kind, field, other in [("review", "reviewers", "source_ids"),
                                   ("fix", "source_ids", "reviewers")]:
            with self.subTest(kind=kind):
                proc = subprocess.run([sys.executable, str(TOOL), "--guide", kind], cwd=self.project,
                                      env=self.env, stdin=subprocess.DEVNULL, capture_output=True,
                                      encoding="utf-8", check=True)
                self.assertIn(f'"type":"{kind}"', proc.stdout)
                self.assertIn(field, proc.stdout)
                self.assertNotIn(other, proc.stdout)
        self.assertEqual(list(self.root.glob("hawk-*")), [])

    def test_start_prints_every_review_rule_with_the_format_and_writes_nothing(self):
        printed = self.start()
        guide = subprocess.run([sys.executable, str(TOOL), "--guide", "review"], cwd=self.project, env=self.env,
                               stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", check=True).stdout
        self.assertIn('"type":"review"', guide)
        self.assertIn(guide, printed)
        references = TOOL.parents[1] / "skills" / "hawk-quick-review" / "references"
        for name in ("review-core.md", "workflow.md", "adjudication.md"):
            with self.subTest(name=name):
                self.assertIn((references / name).read_text(encoding="utf-8"), printed)
                self.assertIn(str(references / name), printed)
        self.assertLess(len(printed), 30_000, "Claude Code cuts longer command output")
        self.assertEqual(list(self.root.glob("hawk-*")), [])
        self.assertEqual(list(self.project.iterdir()), [])

    def test_review_needs_the_start_number_on_every_input_route(self):
        payload = json.dumps(review())
        outside = self.root / "review.json"
        outside.write_bytes(payload.encode("utf-8"))
        routes = {"stdin": (payload, []), "argument": ("", ["--input-json", payload]),
                  "file": ("", ["--file", str(outside)]), "eval": (payload, ["--eval"])}
        for route, (raw, args) in routes.items():
            with self.subTest(route=route):
                self.assertIn("--start", " ".join(self.submit(raw, *args, ok=False, number="wrong")["errors"]))
                self.submit(raw, *args)
        missing = subprocess.run([sys.executable, str(TOOL)], cwd=self.project, env=self.env, input=payload,
                                 capture_output=True, encoding="utf-8")
        self.assertEqual(missing.returncode, 1)
        self.assertIn("--start", " ".join(json.loads(missing.stdout)["errors"]))

    def test_start_number_from_another_project_is_rejected(self):
        number = self.start_number()
        self.assertEqual(number, self.start_number())
        self.project = self.root / "other"
        self.project.mkdir()
        self.submit(review(), ok=False, number=number)

    def test_fix_needs_no_start_number(self):
        fix = dict(version=1, type="fix", language="en", source="legacy", source_ids=["F1"],
                   items=[dict(id="F1", file="x", line=1, status="fixed", summary="Fixed")],
                   verification=["Passed"], docs=["No update needed"])
        proc = subprocess.run([sys.executable, str(TOOL)], cwd=self.project, env=self.env, input=json.dumps(fix),
                              capture_output=True, encoding="utf-8")
        self.assertIs(json.loads(proc.stdout)["accepted"], True)

    def test_reject_then_correct_without_partial_writes(self):
        data = review()
        data["findings"] = [finding(), finding()]
        del data["findings"][0]["impact"]
        data["findings"][1]["priority"] = "P0"
        data["typo"] = True
        rejected = self.submit(data, ok=False)
        self.assertIn("--guide review", rejected["help"])
        errors = rejected["errors"]
        for term in ["findings[0].impact", "findings[1].priority", "duplicates F1", "typo", "ready"]:
            self.assertIn(term, " ".join(errors))
        self.assertEqual(list(self.root.glob("hawk-*")), [])
        data.pop("typo")
        data.update(findings=[finding()], ready=False)
        accepted = self.submit(data)
        self.assertIn("F1 · P1", accepted["report"])
        self.assertIn("src/main.py:9", accepted["report"])
        self.assertNotIn("Ready to commit", accepted["report"])
        self.assertEqual(list(self.project.iterdir()), [])

    def test_invalid_json_and_contract(self):
        for bad in ['{"type":"review","type":"fix"}', "{", [], dict(review(), version=True),
                    dict(review(), reviewers="0"), dict(review(), language=""),
                    dict(review(), compatibility="blocked", compatibility_note="F1"),
                    dict(review(), limitations=["Required check not run"]),
                    dict(review(), ready="false"), dict(review(), ready=False, findings=[dict(finding(), line=0)]),
                    dict(review(), ready=False, findings=[dict(finding(), file="../other")]),
                    dict(review(), ready=False, findings=[dict(finding(), evidence="maybe")]),
                    dict(review(), suggested_tests=[dict(id="S1", file="x", line=2, summary="test")])]:
            with self.subTest(bad=bad):
                self.assertTrue(self.submit(bad, ok=False)["errors"])

    def test_report_identity_is_explicit_and_project_bound(self):
        one = self.submit(review())
        two = self.submit(dict(review(), language="ru", scope="chat"))
        self.assertNotEqual(one["review_id"], two["review_id"])
        self.assertIn("**Reviewers:** 0", two["report"])
        self.assertIn("requested scope", two["report"])
        self.assertEqual(self.submit("", "--read", one["review_id"])["data"], review())
        self.submit("", "--read", "../report.json", ok=False)
        self.project = self.root / "other"
        self.project.mkdir()
        self.submit("", "--read", one["review_id"], ok=False)

    def test_fix_must_address_just_findings_and_simplifications(self):
        data = dict(review(), findings=[finding()], ready=False,
                    simplifications=[dict(id="S1", file="x", line=1, summary="Simplify")],
                    suggested_tests=[dict(id="T1", file="x", line=2, summary="Test")])
        source = self.submit(data)["review_id"]
        fixed = dict(id="F1", file="src/main.py", line=9, status="fixed", summary="Subtracted discount")
        skipped = dict(id="S1", file="x", line=1, status="skipped", summary="Already removed")
        fix = dict(version=1, language="en", type="fix", source=source, items=[fixed, skipped],
                   verification=["Passed"], docs=["No update needed"])
        for items in [[fixed], [fixed, fixed], [fixed, skipped, dict(fixed, id="T1")],
                      [fixed, dict(skipped, id="S2")], [fixed, dict(skipped, status="unknown")],
                      [fixed, dict(skipped, status="blocked")]]:
            with self.subTest(items=items):
                self.submit(dict(fix, items=items), ok=False)
        receipt = self.submit(fix)
        self.assertIn("Fixed F1", receipt["report"])
        self.assertIn("Skipped S1", receipt["report"])
        self.assertIn("F1", self.submit("", "--read", source)["data"]["findings"][0]["id"])
        self.submit(dict(fix, source=receipt["review_id"]), ok=False)
        self.submit(dict(fix, source="legacy"), ok=False)
        legacy = dict(fix, source="legacy", source_ids=["F1", "S1"])
        self.submit(legacy)
        self.submit(dict(legacy, items=[fixed, dict(skipped, status="blocked", options=["Decide"])]))

    def test_reviewer_fields_and_empty_scope(self):
        person = dict(id="one", role="expert", assignment="Migration", model="unknown", reasoning="High")
        data = dict(review(), reviewers=[person])
        del data["single_reason"]
        self.submit(data, ok=False)
        person["reason"] = "Data loss"
        self.assertIn("**Reviewers:** 1", self.submit(data)["report"])
        self.submit(dict(data, reviewers=[person, person]), ok=False)
        empty = dict(review(), empty="Nothing to review.", ready=False)
        del empty["commit"]
        report = self.submit(empty)["report"]
        self.assertIn("Nothing to review.", report)
        self.assertNotIn("Suggested commit message", report)
        self.assertNotIn("Ready to commit", report)

    def test_eval_mode_never_writes(self):
        result = self.submit(review(), "--eval")
        self.assertEqual(result["data"], review())
        self.assertEqual(list(self.root.glob("hawk-*")), [])
        self.assertEqual(list(self.project.iterdir()), [])
