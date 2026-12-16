#!/usr/bin/env python3
"""Count the files and changed lines of uncommitted changes, untracked files included, and compare them with limits.

Counts only; never prints file content. Run inside a git repository.

  diff-size.py --max-files 10 --max-lines 300 [--staged] [-- <path>...]

Without --staged: changes against HEAD plus untracked files that are not ignored.
With --staged: the index against HEAD plus untracked files only among the given paths.
Paths limit both counts.

Exit codes: 0 done, 2 git error or no file matches the given paths.
"""

import argparse
import subprocess
import sys
from pathlib import Path


class GitError(Exception):
    pass


def git(*arguments: str, stdin: bytes = b"") -> bytes:
    completed = subprocess.run(["git", "--no-optional-locks", *arguments], input=stdin, capture_output=True)
    if completed.returncode != 0:
        message = completed.stderr.decode("utf-8", "replace").strip().splitlines()
        raise GitError(message[0] if message else f"git {arguments[0]} failed")
    return completed.stdout


def base_commit() -> str:
    try:
        git("rev-parse", "--verify", "--quiet", "HEAD")
        return "HEAD"
    except GitError:
        return git("hash-object", "-t", "tree", "--stdin").decode().strip()


def tracked_changes(staged: bool, paths: list) -> tuple:
    options = ["--cached"] if staged else []
    output = git("diff", *options, "--numstat", "-z", base_commit(), "--", *paths)
    fields = output.split(b"\0")
    files = lines = 0
    index = 0
    while index < len(fields) and fields[index]:
        added, deleted, path = fields[index].split(b"\t", 2)
        index += 1 if path else 3
        files += 1
        lines += sum(int(count) for count in (added, deleted) if count != b"-")
    return files, lines


def line_count(path: Path) -> int:
    data = path.read_bytes()
    if b"\0" in data[:8000]:
        return 0
    return data.count(b"\n") + (0 if not data or data.endswith(b"\n") else 1)


def untracked_files(staged: bool, paths: list) -> list:
    if staged and not paths:
        return []
    output = git("ls-files", "--others", "--exclude-standard", "-z", "--", *(paths or [":/"]))
    return [Path(name.decode("utf-8", "surrogateescape")) for name in output.split(b"\0") if name]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--max-files", type=int, required=True)
    parser.add_argument("--max-lines", type=int, required=True)
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("paths", nargs="*")
    args = parser.parse_args()
    try:
        tracked, tracked_lines = tracked_changes(args.staged, args.paths)
        untracked = untracked_files(args.staged, args.paths)
        untracked_lines = sum(line_count(path) for path in untracked)
    except (GitError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    files = tracked + len(untracked)
    lines = tracked_lines + untracked_lines
    if args.paths and not files:
        print("error: no changed or untracked file matches the given paths", file=sys.stderr)
        return 2
    within = files <= args.max_files and lines <= args.max_lines
    print(f"files: {files} of {args.max_files} ({tracked} tracked, {len(untracked)} untracked)")
    print(f"lines: {lines} of {args.max_lines}")
    print(f"within size limit: {'yes' if within else 'no'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
