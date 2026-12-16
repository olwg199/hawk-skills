#!/usr/bin/env python3
import argparse
import json
import re
import sys
import tempfile
import uuid
from pathlib import Path

sys.dont_write_bytecode = True
from review_report import decode, render, validate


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


def submitted_text(file):
    if file is None:
        return sys.stdin.buffer.read().decode("utf-8-sig")
    path = Path(file).resolve()
    project = Path.cwd().resolve()
    if path == project or project in path.parents:
        raise ValueError("Write the report file outside the project")
    return path.read_bytes().decode("utf-8-sig")


def guide(kind):
    source = Path(__file__).resolve().parents[1] / "docs" / "submit-review.md"
    common, formats = source.read_text(encoding="utf-8").split("\n### Review\n", 1)
    review, fix = formats.split("\n### Fix\n", 1)
    body = review if kind == "review" else fix.split("\n## Storage\n", 1)[0]
    return common + "\n### " + kind.title() + "\n" + body


def submit(args):
    if args.read:
        return {"accepted": True, "review_id": args.read, "data": read_review(args.read)}
    data = decode(submitted_text(args.file))
    source_ids = None
    if isinstance(data, dict) and data.get("type") == "fix" and data.get("source") not in (None, "legacy"):
        source = read_review(data["source"])
        source_ids = [item["id"] for key in ("findings", "simplifications") for item in source[key]]
    errors = validate(data, source_ids)
    if errors:
        return {"accepted": False, "errors": errors}
    prefix = "rev-" if data["type"] == "review" else "fix-"
    review_id = prefix + uuid.uuid4().hex
    if args.eval:
        result = {"accepted": True, "review_id": review_id, "data": data}
        if source_ids is not None:
            result["source_ids"] = source_ids
        return result
    report = render(data, review_id)
    directory = storage(review_id)
    directory.mkdir(mode=0o700)
    record = {"review_id": review_id, "project": str(Path.cwd()), "data": data}
    (directory / "report.json").write_bytes(json.dumps(record, ensure_ascii=False, indent=2).encode("utf-8"))
    return {"accepted": True, "review_id": review_id, "report": report}


def main():
    parser = argparse.ArgumentParser(description="Submit a review or fix as UTF-8 JSON on stdin from the project root.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--read", metavar="REVIEW_ID", help="load an accepted review from this project")
    modes.add_argument("--eval", action="store_true", help="send the accepted record to the eval runner without writing")
    modes.add_argument("--guide", choices=("review", "fix"), help="show one submission format without reading stdin")
    parser.add_argument("--file", metavar="PATH", help="read the JSON from a file outside the project instead of stdin")
    args = parser.parse_args()
    try:
        if args.guide:
            sys.stdout.buffer.write(guide(args.guide).encode("utf-8"))
            return 0
        result = submit(args)
    except (ValueError, OSError, KeyError, TypeError, RecursionError) as error:
        result = {"accepted": False, "errors": [str(error)]}
    if args.eval:
        result["tool"] = str(Path(__file__).resolve())
    if not result["accepted"]:
        result["help"] = "Use --guide review or --guide fix for the required fields."
    sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False) + "\n").encode("utf-8"))
    return 0 if result["accepted"] else 1


if __name__ == "__main__":
    sys.exit(main())
