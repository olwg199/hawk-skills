#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_report import add_input_arguments, decode, read_input, text

ASK = ("Ask now: use the host's question tool, or if it has none, put `report` in your final reply exactly as it is, "
       "with every option. An earlier message does not count.")


def validate(data):
    if not isinstance(data, dict):
        return ["Expected a JSON object"]
    errors = []
    required = {"language", "question", "options", "recommendation"}
    for key in sorted(required - data.keys()):
        errors.append(f"{key} is required")
    for key in sorted(data.keys() - required):
        errors.append(f"{key} is unknown")
    if data.get("language") not in ("en", "ru"):
        errors.append("language must be en or ru")
    for key in ("question", "recommendation"):
        if key in data and not text(data[key]):
            errors.append(f"{key} must be a nonempty single line")
    options = data.get("options")
    if not isinstance(options, list) or not 2 <= len(options) <= 4:
        errors.append("options must contain 2 to 4 objects")
        return errors
    fields = {"label", "description", "good", "bad", "cost"}
    labels = []
    for index, option in enumerate(options):
        path = f"options[{index}]"
        if not isinstance(option, dict):
            errors.append(f"{path} must be an object")
            continue
        for key in sorted(fields - option.keys()):
            errors.append(f"{path}.{key} is required")
        for key in sorted(option.keys() - fields):
            errors.append(f"{path}.{key} is unknown")
        for key in sorted(fields & option.keys()):
            if not text(option[key]):
                errors.append(f"{path}.{key} must be a nonempty single line")
        if text(option.get("label")):
            labels.append(option["label"].strip())
    if len(labels) != len(set(labels)):
        errors.append("option labels must be distinct")
    return errors


def render(data):
    ru = data["language"] == "ru"
    question, options, good, bad, cost, recommendation = (
        ("Вопрос", "Варианты", "Плюс", "Минус", "Цена", "Рекомендация") if ru else
        ("Question", "Options", "Good", "Bad", "Cost", "Recommendation")
    )
    lines = [f"**{question}** — {data['question']}", "", f"**{options}**"]
    for option in data["options"]:
        lines.extend(["", f"- **{option['label']}** — {option['description']}",
                      f"  - {good} — {option['good']}", f"  - {bad} — {option['bad']}",
                      f"  - {cost} — {option['cost']}"])
    lines.extend(["", f"**{recommendation}** — {data['options'][0]['label']}. {data['recommendation']}"])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Format a question from UTF-8 JSON. Defaults to stdin.",
        epilog='{"language":"en|ru", "question":"...", "options":[{"label":"...", "description":"...", '
               '"good":"...", "bad":"...", "cost":"..."}], "recommendation":"reason"}. '
               'Supply 2–4 options with the recommended one first.')
    add_input_arguments(parser)
    args = parser.parse_args()
    try:
        data = decode(read_input(args.file, args.input_json))
        errors = validate(data)
    except (ValueError, OSError, RecursionError) as error:
        errors = [str(error)]
    result = {"accepted": False, "errors": errors} if errors else {
        "accepted": True, "report": render(data), "options": [option["label"] for option in data["options"]],
        "next": ASK}
    sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False) + "\n").encode("utf-8"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
