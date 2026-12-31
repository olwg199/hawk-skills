#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_report import add_input_arguments, decode, read_input, render, validate

REPOSITORY = Path(__file__).resolve().parents[1]
REVIEW_RULES = tuple(REPOSITORY / "skills" / "hawk-quick-review" / "references" / name
                     for name in ("review-core.md", "workflow.md", "adjudication.md"))

PUBLISH = ("Reply to the user with `report` exactly as it is: the same words, punctuation and layout. "
           "To change anything, correct the JSON and submit it again.")

NOT_SAVED = {"en": "This review could not be saved, so its ID cannot be loaded later: give the fix the whole report.",
             "ru": "Ревью не удалось сохранить, поэтому загрузить его по ID нельзя: для исправления передайте отчёт целиком."}


def storage(review_id):
    if not isinstance(review_id, str) or not re.fullmatch(r"(?:rev|fix)-[0-9a-f]{32}", review_id):
        raise ValueError("Invalid report ID")
    root = Path(tempfile.gettempdir()).resolve()
    if root == Path.cwd() or Path.cwd() in root.parents:
        raise ValueError("Choose a temporary directory outside the project")
    return root / ("hawk-" + review_id)


def read_review(review_id):
    directory = storage(review_id)
    path = directory / "report.json"
    if directory.is_symlink() or path.is_symlink():
        raise ValueError("Refusing a linked review record.")
    if not path.is_file():
        raise ValueError("Review unavailable. Supply the full original report for this project.")
    saved = decode(path.read_text(encoding="utf-8"))
    if saved["project"] != str(Path.cwd()) or saved["review_id"] != review_id:
        raise ValueError("Review ID or project mismatch")
    data = saved["data"]
    if validate(data) or data["type"] != "review":
        raise ValueError("Expected a valid saved review")
    return data


def guide(kind):
    source = REPOSITORY / "docs" / "submit-review.md"
    formats = source.read_text(encoding="utf-8").split("\n## Storage\n", 1)[0]
    common, *sections = re.split(r"\n### (Review|Fix|Report)\n", formats)
    bodies = dict(zip(sections[::2], sections[1::2]))
    return common + "\n### " + kind.title() + "\n" + bodies[kind.title()]


def review_rules():
    return "\n".join(f"===== {path} =====\n\n{path.read_text(encoding='utf-8')}" for path in REVIEW_RULES)


def start_number(rules):
    project = os.path.normcase(Path.cwd().resolve())
    return hashlib.sha256(f"{project}\0{rules}".encode("utf-8")).hexdigest()[:16]


def start():
    rules = review_rules()
    return (f"{rules}\n===== End of the review rules =====\n\n"
            "If any file above is cut, read the rest of it from its path. If the format below is cut, run "
            "--guide review.\n\n"
            f"{guide('review')}\n"
            f"Start number: {start_number(rules)}\n")


def missing_files(data):
    named = [(f"{key}[{i}].file", item["file"]) for key in ("done", "docs", "findings")
             for i, item in enumerate(data.get(key, [])) if "file" in item]
    missing = [(path, file) for path, file in named if not Path(file).exists() and not was_committed(file)]
    record = data.get("record", "none")
    if record != "none" and not Path(record).is_file():
        missing.append(("record", record))
    return [f"{path} does not exist in this project: {file}" for path, file in missing]


def was_committed(file):
    name = "HEAD:./" + file.replace("\\", "/")
    return subprocess.run(["git", "cat-file", "-e", name], capture_output=True).returncode == 0


def submit(args):
    if args.read:
        return {"accepted": True, "review_id": args.read, "data": read_review(args.read)}
    data = decode(read_input(args.file, args.input_json))
    source_ids = None
    if isinstance(data, dict) and data.get("type") == "fix" and data.get("source") not in (None, "legacy"):
        source = read_review(data["source"])
        source_ids = [item["id"] for key in ("findings", "simplifications") for item in source[key]]
    errors = validate(data, source_ids)
    is_review = isinstance(data, dict) and data.get("type") == "review"
    if is_review and args.start_number != start_number(review_rules()):
        errors.append("The start number is missing or out of date. From the project root run "
                      "python3 \"$HOME/.hawk-tools/submit-review.py\" --start (python on Windows), check the review "
                      "against the rules it prints, then submit again with --start-number <number>.")
    if not errors and data["type"] == "report":
        errors = missing_files(data)
    if errors:
        return {"accepted": False, "errors": errors}
    prefix = {"review": "rev-", "fix": "fix-", "report": "rep-"}[data["type"]]
    review_id = prefix + uuid.uuid4().hex
    if args.eval:
        result = {"accepted": True, "review_id": review_id, "data": data}
        if source_ids is not None:
            result["source_ids"] = source_ids
        return result
    report = render(data, review_id)
    if data["type"] != "report":
        try:
            save(review_id, data)
        except OSError:
            if data["type"] == "review":
                report += "\n\n" + NOT_SAVED[data["language"]]
    return {"accepted": True, "review_id": review_id, "report": report, "next": PUBLISH}


def save(review_id, data):
    directory = storage(review_id)
    if os.name == "nt":
        directory.mkdir()
    else:
        directory.mkdir(mode=0o700)
    record = {"review_id": review_id, "project": str(Path.cwd()), "data": data}
    (directory / "report.json").write_bytes(json.dumps(record, ensure_ascii=False, indent=2).encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description="Submit a review, fix or report as UTF-8 JSON from the project root. Defaults to stdin.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--start", action="store_true",
                       help="print the review rules, the submission format and the start number, without reading stdin")
    modes.add_argument("--read", metavar="REVIEW_ID", help="load an accepted review from this project")
    modes.add_argument("--eval", action="store_true", help="send the accepted record to the eval runner without writing")
    modes.add_argument("--guide", choices=("review", "fix", "report"), help="show one submission format without reading stdin")
    parser.add_argument("--start-number", metavar="NUMBER", help="the number printed by --start, required for a review")
    add_input_arguments(parser)
    args = parser.parse_args()
    try:
        if args.start or args.guide:
            printed = start() if args.start else guide(args.guide)
            sys.stdout.buffer.write(printed.encode("utf-8"))
            return 0
        result = submit(args)
    except (ValueError, OSError, KeyError, TypeError, RecursionError) as error:
        result = {"accepted": False, "errors": [str(error)]}
    if args.eval:
        result["tool"] = str(Path(__file__).resolve())
    if not result["accepted"]:
        result["help"] = "Use --guide review, --guide fix or --guide report for the required fields."
    sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False) + "\n").encode("utf-8"))
    return 0 if result["accepted"] else 1


if __name__ == "__main__":
    sys.exit(main())
