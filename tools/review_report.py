import json
import re
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath


REPORT_FIELDS = {"hawk-build": ["record"], "hawk-docs": []}


def add_input_arguments(parser):
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--input-json", metavar="JSON", help="pass one JSON argument instead of stdin")
    inputs.add_argument("--file", metavar="PATH", help="read UTF-8 JSON from a file outside the project")


def read_input(file, input_json=None):
    if input_json is not None:
        return input_json
    if file is None:
        value = sys.stdin.buffer.read().decode("utf-8-sig")
        if not value.strip():
            raise ValueError("Empty stdin. Supply --input-json or --file in the same invocation.")
        return value
    path = Path(file).resolve()
    project = Path.cwd().resolve()
    if path == project or project in path.parents:
        raise ValueError("Write the JSON file outside the project")
    return path.read_bytes().decode("utf-8-sig")


def decode(text):
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f"Duplicate JSON key: {key}")
            obj[key] = value
        return obj

    return json.loads(text, object_pairs_hook=unique)


def text(value):
    return isinstance(value, str) and bool(value.strip()) and value.splitlines() == [value]


def validate(data, source_ids=None):
    errors = []

    def fields(obj, path, required, optional=()):
        for key in required:
            if key not in obj:
                errors.append(f"{path}{key} is required")
        for key in obj:
            if key not in required and key not in optional:
                errors.append(f"{path}{key} is unknown")

    def strings(obj, path, keys):
        for key in keys:
            if key in obj and not text(obj[key]):
                errors.append(f"{path}{key} must be a nonempty single line")

    def choice(obj, path, key, choices):
        if key in obj and obj[key] not in choices:
            errors.append(f"{path}{key} must be one of {', '.join(choices)}")

    def array(key):
        items = data.get(key, [])
        if isinstance(items, list):
            return items
        errors.append(f"{key} must be an array")
        return []

    def rows(key, required, optional=()):
        for i, item in enumerate(array(key)):
            path = f"{key}[{i}]"
            if not isinstance(item, dict):
                errors.append(f"{path} must be an object")
                continue
            fields(item, path + ".", required, optional)
            strings(item, path + ".", [key for key in (*required, *optional) if key not in ("line", "options")])
            yield path, item

    def lines(obj, key, path=""):
        if key in obj and (not isinstance(obj[key], list) or not obj[key] or not all(map(text, obj[key]))):
            errors.append(f"{path}{key} must be a nonempty list of single lines")

    def location(item, path):
        file = item.get("file")
        if text(file) and (PureWindowsPath(file).anchor or ".." in PureWindowsPath(file).parts
                           or not PurePosixPath(file).name):
            errors.append(f"{path}.file must be project-relative")
        if "line" in item and (type(item["line"]) is not int or item["line"] < 1):
            errors.append(f"{path}.line must be a positive integer")

    def statement(value, path):
        if text(value) and value.rstrip(" *_`\"'»”)").endswith("?"):
            errors.append(f"{path} must be a statement; a report asks nothing")

    ids = set()

    def check_id(item, path, prefix):
        identifier = item.get("id")
        if not text(identifier) or not re.fullmatch(prefix + r"[1-9][0-9]*", identifier):
            errors.append(f"{path}.id must match {prefix} followed by a positive number")
        elif identifier in ids:
            errors.append(f"{path}.id duplicates {identifier}")
        else:
            ids.add(identifier)

    def check_findings():
        for path, item in rows("findings", ["id", "file", "line", "title", "priority", "problem", "impact", "evidence", "fix"]):
            check_id(item, path, "F")
            location(item, path)
            choice(item, path + ".", "priority", ("P1", "P2", "P3"))
            choice(item, path + ".", "evidence", ("confirmed", "inferred"))

    if not isinstance(data, dict):
        return ["Expected a JSON object"]
    base = ["version", "type", "language"]
    if type(data.get("version")) is not int or data["version"] != 1:
        errors.append("version must be 1")
    if data.get("language") not in ("en", "ru"):
        errors.append("language must be en or ru")
    if data.get("type") == "fix":
        fields(data, "", base + ["source", "items", "verification", "docs"], ["source_ids", "suggestions", "notes"])
        for key in ("verification", "docs", "suggestions", "notes"):
            lines(data, key)
        for path, item in rows("items", ["id", "file", "line", "status", "summary"], ["options"]):
            check_id(item, path, "[FS]")
            location(item, path)
            choice(item, path + ".", "status", ("active", "fixed", "skipped", "blocked", "verification failed"))
            lines(item, "options", path + ".")
            if item.get("status") == "blocked" and "options" not in item:
                errors.append(f"{path}.options is required for blocked items")
        if data.get("source") == "legacy":
            expected = array("source_ids")
            if not expected:
                errors.append("source_ids must list the original F/S IDs for legacy input")
        elif not isinstance(source_ids, list) or not re.fullmatch(r"rev-[0-9a-f]{32}", str(data.get("source"))):
            errors.append("source must identify an accepted review in this project")
            expected = []
        else:
            if "source_ids" in data:
                errors.append("source_ids is only for legacy input")
            expected = source_ids
        if not all(text(i) and re.fullmatch(r"[FS][1-9][0-9]*", i) for i in expected):
            errors.append("source_ids must contain only F/S IDs")
        elif len(set(expected)) != len(expected):
            errors.append("source_ids must be unique")
        elif ids != set(expected):
            errors.append(f"items must cover exactly these IDs: {', '.join(expected)}")
        return errors

    if data.get("type") == "report":
        extra = REPORT_FIELDS.get(data.get("skill"), []) if text(data.get("skill")) else []
        fields(data, "", base + ["skill", "outcome", "done", "checked", "docs"] + extra,
               ["open", "findings", "suggestions", "notes"])
        choice(data, "", "skill", tuple(REPORT_FIELDS))
        strings(data, "", ["outcome", "record"])
        statement(data.get("outcome"), "outcome")
        if data.get("record", "none") != "none":
            location({"file": data["record"]}, "record")
        for key in ("open", "suggestions", "notes"):
            lines(data, key)
            for i, value in enumerate(data[key] if isinstance(data.get(key), list) else []):
                statement(value, f"{key}[{i}]")
        for key, required, optional in (("done", ["summary"], ["file", "line"]), ("docs", ["file", "summary"], [])):
            for path, item in rows(key, required, optional):
                location(item, path)
                statement(item.get("summary"), path + ".summary")
                if "line" in item and "file" not in item:
                    errors.append(f"{path}.line needs a file")
        for path, item in rows("checked", ["check", "result"], ["note"]):
            choice(item, path + ".", "result", ("passed", "failed", "not run"))
            if item.get("result") == "failed" and not data.get("open"):
                errors.append(f"{path} failed, so open must say what is left")
            if item.get("result") == "not run" and "note" not in item:
                errors.append(f"{path}.note must say why the check was not run")
        if not array("checked"):
            errors.append("checked must name at least one check, with result \"not run\" when none ran")
        if not any(data.get(key) for key in ("done", "docs", "open", "findings")):
            errors.append("the report must have an entry in done, docs, open or findings")
        check_findings()
        return errors

    if data.get("type") != "review":
        return errors + ["type must be review, fix or report"]
    required = ["scope", "reviewers", "findings", "simplifications", "suggested_tests", "compatibility", "ready"]
    notes = ["not_reviewed", "not_re_reviewed", "untracked", "device", "checks", "limitations", "notes"]
    single = ["commit", "single_reason", "compatibility_note", "empty"]
    fields(data, "", base + required, single + notes)
    strings(data, "", ["scope"] + single)
    for key in notes:
        lines(data, key)
    choice(data, "", "compatibility", ("passed", "blocked", "not verified"))
    if data.get("compatibility") != "passed" and not data.get("compatibility_note"):
        errors.append("compatibility_note must identify blocking findings or the open question")
    if type(data.get("ready")) is not bool:
        errors.append("ready must be true or false")
    if data.get("ready") is True and (data.get("findings") or data.get("empty") or data.get("limitations")
                                      or data.get("compatibility") != "passed"):
        errors.append("ready cannot be true with findings, limitations, an empty scope or unresolved compatibility")
    if data.get("empty"):
        if data.get("findings") and data.get("compatibility") != "blocked":
            errors.append("empty scope allows only blocking compatibility findings")
        if any(data.get(k) for k in ("simplifications", "suggested_tests", "commit")):
            errors.append("empty scope cannot contain suggestions or a commit message")
    elif not data.get("commit"):
        errors.append("commit is required for nonempty reviews")
    elif text(data["commit"]) and (not data["commit"].endswith(".") or not data["commit"][0].isupper()):
        errors.append("commit must start with an uppercase letter and end with a period")
    if data.get("reviewers") == [] and not data.get("single_reason"):
        errors.append("single_reason is required when no reviewers ran")
    if data.get("reviewers") and "single_reason" in data:
        errors.append("single_reason only applies when no reviewers ran")
    reviewers = set()
    for path, item in rows("reviewers", ["id", "assignment", "model", "reasoning", "role"], ["reason"]):
        choice(item, path + ".", "role", ("helper", "expert"))
        if text(item.get("id")):
            if item["id"] in reviewers:
                errors.append(f"{path}.id must identify a distinct reviewer")
            reviewers.add(item["id"])
        if (item.get("role") == "expert" or "high" in str(item.get("reasoning")).lower()) and not item.get("reason"):
            errors.append(f"{path}.reason is required for expert or High review")
    common = ["id", "file", "line"]
    check_findings()
    if data.get("empty") and ids and not ids.issubset(re.findall(r"\bF[1-9][0-9]*\b", str(data.get("compatibility_note")))):
        errors.append("compatibility_note must name each finding in an empty scope")
    for key, prefix in (("simplifications", "S"), ("suggested_tests", "T")):
        for path, item in rows(key, common + ["summary"]):
            check_id(item, path, prefix)
            location(item, path)
        if len(array(key)) > 3:
            errors.append(f"{key} allows at most three items")
    return errors


def render(data, review_id):
    def tr(en, ru):
        return ru if data["language"] == "ru" else en

    def location(item):
        return f"`{item['file']}:{item['line']}`"

    def lines(*values):
        return "  \n".join(values)

    def section(key, en, ru=None):
        if data.get(key):
            title = tr(en, ru) if ru else en
            blocks.append("\n".join([f"**{title}**", *("- " + value for value in data[key])]))

    def findings(problem, impact, fix):
        for item in data["findings"]:
            blocks.append("\n".join([
                f"- **{item['id']} · {item['priority']} · {location(item)} — {item['title']}**",
                f"  - **{problem}:** {item['problem']}",
                f"  - **{impact}:** {item['impact']} ({item['evidence']})",
                f"  - **{fix}:** {item['fix']}"]))

    blocks = []
    if data["type"] == "report":
        skill = data["skill"]
        done = []
        for item in data["done"]:
            place = location(item) if "line" in item else f"`{item['file']}`" if "file" in item else ""
            done.append(" — ".join(filter(None, [place, item["summary"]])))
        results = {"passed": "прошла", "failed": "не прошла", "not run": "не запускалась"}
        checked = [" — ".join(filter(None, [item["check"], tr(item["result"], results[item["result"]]), item.get("note")]))
                   for item in data["checked"]]
        docs = [f"`{item['file']}` — {item['summary']}" for item in data["docs"]]
        record = data.get("record", "none")
        short = [f"**{data['outcome']}**"]
        for title, values in [
            (tr("Done", "Сделано"), done),
            (tr("Checked", "Проверено"), checked),
            ("Docs", docs or [tr("nothing to update", "обновлять нечего")]),
            (tr("Record", "Запись"), [f"`{record}`"] if record != "none" else []),
            (tr("Open", "Открыто"), data.get("open", [])),
            (tr("Suggestions", "Предложения"), data.get("suggestions", [])),
            (tr("Notes", "Заметки"), data.get("notes", [])),
        ]:
            if len(values) == 1:
                short.append(f"**{title}:** {values[0]}")
            elif values:
                blocks.extend([lines(*short)] if short else [])
                short = []
                blocks.append("\n".join([f"**{title}:**", *("- " + value for value in values)]))
        blocks.extend([lines(*short)] if short else [])
        if data.get("findings"):
            blocks.append(f"**{tr('Findings', 'Проблемы')}**")
            findings(tr("What breaks", "Что ломается"), tr("Why it matters", "Почему важно"), tr("Fix", "Исправление"))
    elif data["type"] == "fix":
        skill = "hawk-fix-review-findings"
        blocks.append("### " + tr("Fix review findings", "Исправления по ревью"))
        statuses = {"active": "В работе", "fixed": "Исправлено", "skipped": "Пропущено",
                    "blocked": "Заблокировано", "verification failed": "Проверка не прошла"}
        items = []
        for item in data["items"]:
            status = tr(item["status"].capitalize(), statuses[item["status"]])
            items.append(f"- **{status} {item['id']} {location(item)}** — {item['summary']}")
            items.extend("  - " + option for option in item.get("options", []))
        blocks.append("\n".join(items))
        section("suggestions", "Suggestions", "Предложения")
        section("verification", "Verification", "Проверка")
        section("docs", "Docs", "Документация")
        section("notes", "Notes", "Заметки")
    else:
        skill = "hawk-quick-review"
        blocks.append("### Code review")
        reviewers = []
        for item in data["reviewers"]:
            detail = f"{item['assignment']} · {item['model']} · {item['reasoning']}"
            reviewers.append(detail + (" — " + item["reason"] if item.get("reason") else ""))
        header = [f"**Scope:** {data['scope']}"]
        if not reviewers:
            header.append(f"**Review mode:** {data['single_reason']}")
        count = f"**Reviewers:** {len(reviewers)}"
        header.append(count + " — " + reviewers[0] if len(reviewers) == 1 else count)
        several = ["- " + detail for detail in reviewers] if len(reviewers) > 1 else []
        blocks.append("\n".join([lines(*header), *several]))
        if data.get("empty"):
            blocks.append(f"**{data['empty']}**")
        elif not data["findings"]:
            blocks.append("**Findings:** No issues found.")
        if data["findings"]:
            blocks.append("**Findings**")
        findings("What breaks", "Why it matters", "Fix")
        status = [f"**Knowledge and agent compatibility:** {data['compatibility']}" +
                  (" — " + data["compatibility_note"] if data.get("compatibility_note") else "")]
        if data["ready"]:
            status.append("**Ready to commit from review perspective.**" if data["scope"] in ("all", "full")
                          else "**Ready to commit the requested scope from review perspective.**")
        blocks.append(lines(*status))
        for key, title in [("not_reviewed", "Not reviewed (outside requested scope)"),
                           ("not_re_reviewed", "Not re-reviewed"),
                           ("untracked", "Untracked files not fully reviewed"),
                           ("device", "Not verified on a device"),
                           ("checks", "Checked"), ("limitations", "Limitations"), ("notes", "Notes")]:
            section(key, title)
        for key, title in [("simplifications", "Nice-to-have simplification leads"),
                           ("suggested_tests", "Suggested tests")]:
            if data[key]:
                blocks.append("\n".join([f"**{title}**", *(
                    f"- **{item['id']} {location(item)}** — {item['summary']}" for item in data[key])]))
        if data.get("commit"):
            blocks.append(f"**Suggested commit message:** {data['commit']}")
    blocks.append(f"ID: `{review_id}` · Generated with {skill}")
    return "\n\n".join(blocks)
