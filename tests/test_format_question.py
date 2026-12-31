import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "format-question.py"


class FormatQuestionTests(unittest.TestCase):
    def run_cli(self, value):
        result = subprocess.run([sys.executable, str(SCRIPT)], input=value, capture_output=True)
        return result.returncode, json.loads(result.stdout)

    def example(self):
        return {"language": "en", "question": "Which?", "recommendation": "It helps",
                "options": [{"label": label, "description": "Description", "good": "Good",
                             "bad": "Bad", "cost": "Cost"} for label in ("First", "Second")]}

    def test_localized_output_and_first_recommendation(self):
        for language, heading in (("en", "Recommendation"), ("ru", "Рекомендация")):
            data = self.example()
            data["language"] = language
            code, result = self.run_cli(json.dumps(data).encode())
            self.assertEqual(code, 0)
            self.assertTrue(result["accepted"])
            self.assertEqual(result["options"], ["First", "Second"])
            self.assertEqual(list(result)[-1], "next")
            self.assertIn("with every option", result["next"])
            self.assertIn(f"**{heading}** — First. It helps", result["report"])
            for field in ("Description", "Good", "Bad", "Cost"):
                self.assertEqual(result["report"].count("— " + field), 2)

    def test_argument_and_stdin_return_the_same_question_and_errors(self):
        for data in (self.example(), dict(self.example(), options=[])):
            value = json.dumps(data)
            proc = subprocess.run([sys.executable, str(SCRIPT), "--input-json", value],
                                  stdin=subprocess.DEVNULL, capture_output=True)
            self.assertEqual((proc.returncode, json.loads(proc.stdout)), self.run_cli(value.encode()))

    def test_file_input_is_read_only_from_outside_the_project(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp) / "project"
            project.mkdir()
            for folder, accepted in ((Path(temp), True), (project, False)):
                file = folder / "question.json"
                file.write_bytes(json.dumps(self.example()).encode())
                result = subprocess.run([sys.executable, str(SCRIPT), "--file", str(file)], cwd=project,
                                        stdin=subprocess.DEVNULL, capture_output=True)
                self.assertIs(json.loads(result.stdout)["accepted"], accepted)

    def test_option_limits_and_actionable_errors(self):
        for count in (1, 4, 5):
            data = self.example()
            data["options"] = [dict(data["options"][0], label=str(i)) for i in range(count)]
            code, result = self.run_cli(json.dumps(data).encode())
            self.assertEqual(result["accepted"], count == 4)
            self.assertEqual(code, 0 if count == 4 else 1)
        data = self.example()
        del data["options"][1]["cost"]
        code, result = self.run_cli(json.dumps(data).encode())
        self.assertEqual(code, 1)
        self.assertIn("options[1].cost", " ".join(result["errors"]))
        self.assertNotIn("next", result)

    def test_invalid_inputs(self):
        cases = []
        data = self.example()
        data["options"][1]["label"] = "First"
        cases.append(json.dumps(data).encode())
        data = self.example()
        data["question"] = "two\nlines"
        cases.append(json.dumps(data).encode())
        data = self.example()
        data["options"][0]["extra"] = "unknown"
        cases.append(json.dumps(data).encode())
        duplicate = json.dumps(self.example()).replace('"language":', '"language":"ru","language":')
        cases.extend([duplicate.encode(), b'\xff'])
        for value in cases:
            code, result = self.run_cli(value)
            self.assertEqual(code, 1)
            self.assertFalse(result["accepted"])
            self.assertTrue(result["errors"])


if __name__ == "__main__":
    unittest.main()
