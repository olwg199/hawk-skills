#!/usr/bin/env python3
"""Edit text files exactly, keeping each file's encoding, byte-order mark and line endings.

replace  put the given new text in place of text that appears exactly once; preview unless --apply is given.

Exit codes: 0 done, 2 usage or read error (nothing is written).
"""

import argparse
import sys
from pathlib import Path


class EditError(Exception):
    pass


class TextFile:
    """A UTF-8 text file kept as text with LF line endings, saved back with its own endings and byte-order mark."""

    def __init__(self, path: Path):
        self.path = path
        try:
            raw = path.read_bytes()
            text = raw.decode("utf-8-sig")
        except (OSError, UnicodeDecodeError) as error:
            raise EditError(f"cannot read {path}: {error}") from error
        self.bom = raw.startswith(b"\xef\xbb\xbf")
        crlf = text.count("\r\n")
        bare_lf = text.count("\n") - crlf
        if crlf and bare_lf:
            raise EditError(f"{path} mixes CRLF and LF line endings; fix them before editing")
        self.newline = "\r\n" if crlf else "\n"
        self.text = text.replace("\r\n", "\n")

    def save(self) -> None:
        text = ("\ufeff" if self.bom else "") + self.text.replace("\n", self.newline)
        self.path.write_bytes(text.encode("utf-8"))


def given_text(value, path, name: str) -> str:
    if (value is None) == (path is None):
        raise EditError(f"give exactly one of --{name} and --{name}-file")
    if path is None:
        return value.replace("\r\n", "\n")
    try:
        return Path(path).read_bytes().decode("utf-8-sig").replace("\r\n", "\n").rstrip("\n")
    except (OSError, UnicodeDecodeError) as error:
        raise EditError(f"cannot read {path}: {error}") from error


def replace(args) -> int:
    old = given_text(args.old, args.old_file, "old")
    new = given_text(args.new, args.new_file, "new")
    if not old:
        raise EditError("the old text is empty")
    target = TextFile(Path(args.file))
    start = target.text.find(old)
    if start == -1 or target.text.find(old, start + 1) != -1:
        found = "does not contain" if start == -1 else "contains more than once"
        raise EditError(f"{args.file} {found} the old text; it must appear exactly once")
    line = target.text[:start].count("\n") + 1
    print(f"{args.file}:{line}:\n  - {old}\n  + {new}")
    target.text = target.text.replace(old, new)
    if args.apply:
        target.save()
        print("Applied.")
    else:
        print("Preview only. Run again with --apply to write.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("replace", help="put the given new text in place of text that appears exactly once")
    command.add_argument("file")
    command.add_argument("--old", help="the exact text to replace")
    command.add_argument("--old-file", help="a file holding the exact text to replace")
    command.add_argument("--new", help="the exact text to put in its place")
    command.add_argument("--new-file", help="a file holding the exact text to put in its place")
    command.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        return replace(args)
    except EditError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
