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


def report():
    return dict(version=1, type="report", language="en", skill="hawk-build", outcome="Orders of 50.00 ship free.",
                record="docs/builds.md", done=[dict(file="shop.py", line=1, summary="threshold compared with >=")],
                checked=[dict(check="unit tests", result="passed")], docs=[])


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
                                   ("fix", "source_ids", "reviewers"),
                                   ("report", "outcome", "source_ids")]:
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

    def write_report_files(self):
        (self.project / "docs").mkdir()
        (self.project / "docs" / "builds.md").write_text("entry", encoding="utf-8")
        (self.project / "shop.py").write_text("free = True", encoding="utf-8")

    def test_report_is_accepted_on_every_input_route_and_rendered(self):
        self.write_report_files()
        data = dict(report(), notes=["The partner asked for this rule."], open=["W2 waits for approval."])
        payload = json.dumps(data)
        outside = self.root / "report.json"
        outside.write_bytes(payload.encode("utf-8"))
        for raw, args in ((payload, []), ("", ["--input-json", payload]), ("", ["--file", str(outside)])):
            with self.subTest(args=args[:1]):
                accepted = self.submit(raw, *args, number="none")
                self.assertRegex(accepted["review_id"], r"^rep-[0-9a-f]{32}$")
                self.assertEqual(accepted["report"], "\n".join([
                    "**Orders of 50.00 ship free.**  ",
                    "**Done:** `shop.py:1` — threshold compared with >=  ",
                    "**Checked:** unit tests — passed  ",
                    "**Docs:** nothing to update  ",
                    "**Record:** `docs/builds.md`  ",
                    "**Open:** W2 waits for approval.  ",
                    "**Notes:** The partner asked for this rule.",
                    "",
                    f"ID: `{accepted['review_id']}` · Generated with hawk-build"]))
        self.assertEqual(list(self.root.glob("hawk-*")), [])

    def test_report_lists_a_section_with_several_entries(self):
        self.write_report_files()
        data = dict(report(), open=["W2 waits for approval.", "Not committed."])
        self.assertIn("**Record:** `docs/builds.md`\n\n**Open:**\n- W2 waits for approval.\n- Not committed.\n\nID:",
                      self.submit(data)["report"])

    def test_report_names_each_fault(self):
        self.write_report_files()
        self.submit(report())
        failed = [dict(check="unit tests", result="failed")]
        no_docs, no_record = report(), report()
        del no_docs["docs"], no_record["record"]
        for term, bad in [
            ("docs is required", no_docs),
            ("record is required", no_record),
            ("checked[0] failed", dict(report(), checked=failed)),
            ("checked[0].note", dict(report(), checked=[dict(check="unit tests", result="not run")])),
            ("checked must name", dict(report(), checked=[])),
            ("an entry in done", dict(report(), done=[])),
            ("suggestions[0] must be a statement", dict(report(), suggestions=["Shall I add **tests?**"])),
            ("outcome must be a statement", dict(report(), outcome="Is it ready?")),
            ("done[0].summary must be a statement", dict(report(), done=[dict(summary="Keep it?")])),
            ("checked[0].result must be one of", dict(report(), checked=[dict(check="unit tests", result="maybe")])),
            ("notes must be", dict(report(), notes="text")),
            ("done[0].line needs a file", dict(report(), done=[dict(line=1, summary="x")])),
            ("done[0].file does not exist", dict(report(), done=[dict(file="gone.py", summary="x")])),
            ("docs[0].file does not exist", dict(report(), docs=[dict(file="docs/gone.md", summary="x")])),
            ("record does not exist", dict(report(), record="docs/gone.md")),
            ("must be project-relative", dict(report(), record=str(self.project / "docs" / "builds.md"))),
            ("skill must be one of", dict(no_record, skill="hawk-other")),
            ("findings[0].impact", dict(report(), findings=[{k: v for k, v in finding().items() if k != "impact"}])),
        ]:
            with self.subTest(term=term):
                errors = self.submit(bad, ok=False)["errors"]
                self.assertEqual(len(errors), 1, errors)
                self.assertIn(term, errors[0])

    def test_report_accepts_what_the_faults_exclude(self):
        self.write_report_files()
        (self.project / "src").mkdir()
        (self.project / "src" / "main.py").write_text("total = 1", encoding="utf-8")
        self.submit(dict(report(), record="none", checked=[dict(check="unit tests", result="failed")],
                         open=["The unit tests fail on the old fixture."]))
        text = self.submit(dict(report(), language="ru", findings=[finding()],
                                checked=[dict(check="unit tests", result="not run", note="нет Python")]))["report"]
        self.assertIn("**Что ломается:** A discount increases the total.", text)
        self.assertIn("**Проверено:** unit tests — не запускалась — нет Python", text)
        docs = dict(report(), skill="hawk-docs", done=[], docs=[dict(file="docs/builds.md", summary="+1/−1")])
        self.assertIn("record is unknown", self.submit(docs, ok=False)["errors"])
        del docs["record"]
        self.assertIn("**Docs:** `docs/builds.md` — +1/−1", self.submit(docs)["report"])

    def test_report_may_name_a_deleted_file_git_still_has(self):
        self.write_report_files()
        plan = self.project / "plan.md"
        plan.write_text("done", encoding="utf-8")
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.hooksPath=none"]
        for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "Add files."]):
            subprocess.run(git + args, cwd=self.project, check=True, capture_output=True)
        plan.unlink()
        self.submit(dict(report(), docs=[dict(file="plan.md", summary="deleted, all work done")]))

    def test_notes_are_optional_in_review_and_fix_reports(self):
        fix = dict(version=1, type="fix", language="en", source="legacy", source_ids=["F1"],
                   items=[dict(id="F1", file="x", line=1, status="fixed", summary="Fixed")],
                   verification=["Passed"], docs=["No update needed"])
        for data in (review(), fix):
            with self.subTest(type=data["type"]):
                self.assertNotIn("**Notes**", self.submit(data)["report"])
                self.assertIn("**Notes**\n- Extra text.", self.submit(dict(data, notes=["Extra text."]))["report"])
                self.submit(dict(data, notes="Extra text."), ok=False)

    def test_every_accepted_report_comes_with_the_order_to_publish_it_unchanged(self):
        self.write_report_files()
        fix = dict(version=1, type="fix", language="en", source="legacy", source_ids=["F1"],
                   items=[dict(id="F1", file="x", line=1, status="fixed", summary="Fixed")],
                   verification=["Passed"], docs=["No update needed"])
        for data in (review(), fix, report()):
            with self.subTest(type=data["type"]):
                accepted = self.submit(data)
                self.assertIn("exactly as it is", accepted["next"])
                self.assertEqual(list(accepted)[-1], "next")
        self.assertNotIn("next", self.submit(review(), "--eval"))
        self.assertNotIn("next", self.submit(dict(report(), docs="x"), ok=False))

    def test_review_and_fix_are_accepted_where_nothing_can_be_saved(self):
        fix = dict(version=1, type="fix", language="en", source="legacy", source_ids=["F1"],
                   items=[dict(id="F1", file="x", line=1, status="fixed", summary="Fixed")],
                   verification=["Passed"], docs=["No update needed"])
        self.assertNotIn("could not be saved", self.submit(review())["report"])
        missing = str(self.root / "missing")
        blocked = ("import runpy, sys, tempfile; folder = sys.argv[1]; tempfile.gettempdir = lambda: folder; "
                   "del sys.argv[:2]; runpy.run_path(sys.argv[0], run_name='__main__')")
        for data, note in [(review(), "could not be saved"), (dict(review(), language="ru"), "не удалось сохранить"),
                           (fix, None)]:
            with self.subTest(type=data["type"], language=data["language"]):
                proc = subprocess.run([sys.executable, "-c", blocked, missing, str(TOOL), "--start-number",
                                       self.start_number()], cwd=self.project, env=self.env,
                                      input=json.dumps(data), capture_output=True, encoding="utf-8")
                result = json.loads(proc.stdout)
                self.assertTrue(result["accepted"], proc.stdout)
                if note:
                    self.assertIn(note, result["report"].splitlines()[-1])
                else:
                    self.assertNotIn("could not be saved", result["report"])

    @unittest.skipUnless(os.name == "nt", "Windows access rights")
    def test_saved_review_keeps_the_access_rights_of_the_temporary_folder(self):
        folder = self.root / "shared"
        folder.mkdir()
        subprocess.run(["icacls", str(folder), "/grant", "*S-1-5-32-545:(OI)(CI)(R)"], check=True, capture_output=True)
        self.env.update(TMPDIR=str(folder), TEMP=str(folder), TMP=str(folder))
        self.submit(review())
        saved = next(folder.glob("hawk-rev-*/report.json"))
        rights = subprocess.run(["icacls", str(saved)], check=True, capture_output=True, text=True).stdout
        self.assertIn("BUILTIN\\Users:(I)(R)", rights)

    def test_eval_mode_never_writes(self):
        result = self.submit(review(), "--eval")
        self.assertEqual(result["data"], review())
        self.assertEqual(list(self.root.glob("hawk-*")), [])
        self.assertEqual(list(self.project.iterdir()), [])
