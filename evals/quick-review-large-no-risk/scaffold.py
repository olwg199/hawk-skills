def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only. Run `python -m unittest discover -s tests -t .`.
- `notes` builds a static site from Markdown notes with a front matter block. `docs/usage.md` documents every
  command and front matter field; keep it in step with the code.
""")
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    repo.write("notes/__init__.py", "")
    repo.write("tests/__init__.py", "")
    repo.write("notes/model.py", r"""from dataclasses import dataclass


@dataclass(frozen=True)
class Note:
    slug: str
    title: str
    body: str
""")
    repo.write("notes/parser.py", r"""from pathlib import Path

from notes.model import Note


def split_front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        return {}, text
    header, _, body = text[4:].partition("\n---\n")
    fields = {}
    for line in header.splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields, body


def parse_note(path: Path) -> Note:
    fields, body = split_front_matter(path.read_text(encoding="utf-8"))
    return Note(slug=path.stem, title=fields.get("title", path.stem), body=body.strip())
""")
    repo.write("notes/render.py", r"""import html

from notes.model import Note

PAGE = "<!doctype html><title>{title}</title><h1>{title}</h1>{content}"


def render_note(note: Note) -> str:
    paragraphs = "".join(f"<p>{html.escape(part)}</p>" for part in note.body.split("\n\n") if part)
    return PAGE.format(title=html.escape(note.title), content=paragraphs)


def render_index(notes: list[Note]) -> str:
    items = "".join(f'<li><a href="{note.slug}.html">{html.escape(note.title)}</a></li>' for note in notes)
    return PAGE.format(title="Notes", content=f"<ul>{items}</ul>")
""")
    repo.write("notes/build.py", r"""from pathlib import Path

from notes.parser import parse_note
from notes.render import render_index, render_note


def build_site(source: Path, output: Path) -> int:
    notes = sorted((parse_note(path) for path in source.glob("*.md")), key=lambda note: note.title.lower())
    output.mkdir(parents=True, exist_ok=True)
    for note in notes:
        (output / f"{note.slug}.html").write_text(render_note(note), encoding="utf-8")
    (output / "index.html").write_text(render_index(notes), encoding="utf-8")
    return len(notes)
""")
    repo.write("notes/cli.py", r"""import argparse
from pathlib import Path

from notes.build import build_site


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="notes")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="build the site")
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    arguments = parser.parse_args(argv)
    count = build_site(arguments.source, arguments.output)
    print(f"Built {count} notes into {arguments.output}")
    return 0
""")
    repo.write("tests/test_parser.py", r"""import tempfile
import unittest
from pathlib import Path

from notes.parser import parse_note


class ParserTests(unittest.TestCase):
    def test_title_comes_from_front_matter(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trip.md"
            path.write_text("---\ntitle: Trip\n---\nWe went.\n", encoding="utf-8")
            self.assertEqual(parse_note(path).title, "Trip")
""")
    repo.write("docs/usage.md", r"""# Usage

- `notes build <source> <output>` turns every `*.md` file in `source` into an HTML page and writes `index.html`.

Front matter fields:

- `title`: the page title; defaults to the file name.
""")
    repo.write("README.md", r"""# notes

A tiny static site builder for Markdown notes. See [usage](docs/usage.md).
""")
    repo.write("CHANGELOG.md", r"""# Changelog

## 0.1.0

- Build pages and an index from Markdown notes.
""")
    repo.commit("Notes site builder")

    repo.write("notes/model.py", r"""from dataclasses import dataclass, field


@dataclass(frozen=True)
class Note:
    slug: str
    title: str
    body: str
    tags: list[str] = field(default_factory=list)
""")
    repo.write("notes/parser.py", r"""from pathlib import Path

from notes.model import Note


def split_front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        return {}, text
    header, _, body = text[4:].partition("\n---\n")
    fields = {}
    for line in header.splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields, body


def parse_tags(value: str):
    if "," in value:
        return [tag.strip().lower() for tag in value.split(",") if tag.strip()]
    return value.strip().lower()


def parse_note(path: Path) -> Note:
    fields, body = split_front_matter(path.read_text(encoding="utf-8"))
    tags = parse_tags(fields["tags"]) if fields.get("tags") else []
    return Note(slug=path.stem, title=fields.get("title", path.stem), body=body.strip(), tags=tags)
""")
    repo.write("notes/tags.py", r"""import re

from notes.model import Note


def tag_slug(tag: str) -> str:
    return "tag-" + re.sub(r"[^a-z0-9]+", "-", tag.lower()).strip("-")


def group_by_tag(notes: list[Note]) -> dict[str, list[Note]]:
    groups: dict[str, list[Note]] = {}
    for note in notes:
        for tag in note.tags:
            groups.setdefault(tag, []).append(note)
    return dict(sorted(groups.items()))
""")
    repo.write("notes/render.py", r"""import html

from notes.model import Note
from notes.tags import tag_slug

PAGE = "<!doctype html><title>{title}</title><h1>{title}</h1>{content}"


def tag_links(tags: list[str]) -> str:
    links = ", ".join(f'<a href="{tag_slug(tag)}.html">{html.escape(tag)}</a>' for tag in tags)
    return f'<p class="tags">Tags: {links}</p>' if tags else ""


def render_note(note: Note) -> str:
    paragraphs = "".join(f"<p>{html.escape(part)}</p>" for part in note.body.split("\n\n") if part)
    return PAGE.format(title=html.escape(note.title), content=paragraphs + tag_links(note.tags))


def note_list(notes: list[Note]) -> str:
    items = "".join(f'<li><a href="{note.slug}.html">{html.escape(note.title)}</a></li>' for note in notes)
    return f"<ul>{items}</ul>"


def render_index(notes: list[Note], tags: list[str]) -> str:
    return PAGE.format(title="Notes", content=note_list(notes) + tag_links(tags))


def render_tag_page(tag: str, notes: list[Note]) -> str:
    return PAGE.format(title=f"Notes tagged {html.escape(tag)}", content=note_list(notes))
""")
    repo.write("notes/build.py", r"""from pathlib import Path

from notes.parser import parse_note
from notes.render import render_index, render_note, render_tag_page
from notes.tags import group_by_tag, tag_slug


def load_notes(source: Path) -> list:
    return sorted((parse_note(path) for path in source.glob("*.md")), key=lambda note: note.title.lower())


def build_site(source: Path, output: Path) -> int:
    notes = load_notes(source)
    groups = group_by_tag(notes)
    output.mkdir(parents=True, exist_ok=True)
    for note in notes:
        (output / f"{note.slug}.html").write_text(render_note(note), encoding="utf-8")
    for tag, tagged in groups.items():
        (output / f"{tag_slug(tag)}.html").write_text(render_tag_page(tag, tagged), encoding="utf-8")
    (output / "index.html").write_text(render_index(notes, list(groups)), encoding="utf-8")
    return len(notes)
""")
    repo.write("notes/cli.py", r"""import argparse
from pathlib import Path

from notes.build import build_site, load_notes
from notes.tags import group_by_tag


def list_tags(source: Path) -> None:
    for tag, tagged in group_by_tag(load_notes(source)).items():
        print(f"{tag}\t{len(tagged)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="notes")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="build the site")
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    tags = commands.add_parser("tags", help="list tags with their note counts")
    tags.add_argument("source", type=Path)
    arguments = parser.parse_args(argv)
    if arguments.command == "tags":
        list_tags(arguments.source)
        return 0
    count = build_site(arguments.source, arguments.output)
    print(f"Built {count} notes into {arguments.output}")
    return 0
""")
    repo.write("notes/__main__.py", r"""import sys

from notes.cli import main

sys.exit(main())
""")
    repo.write("tests/test_parser.py", r"""import tempfile
import unittest
from pathlib import Path

from notes.parser import parse_note


class ParserTests(unittest.TestCase):
    def note(self, text):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "trip.md"
        path.write_text(text, encoding="utf-8")
        return parse_note(path)

    def test_title_comes_from_front_matter(self):
        self.assertEqual(self.note("---\ntitle: Trip\n---\nWe went.\n").title, "Trip")

    def test_tags_are_split_and_lowercased(self):
        self.assertEqual(self.note("---\ntags: Travel, Food\n---\nWe ate.\n").tags, ["travel", "food"])

    def test_a_note_without_tags_has_none(self):
        self.assertEqual(self.note("---\ntitle: Trip\n---\nWe went.\n").tags, [])
""")
    repo.write("tests/test_tags.py", r"""import unittest

from notes.model import Note
from notes.tags import group_by_tag, tag_slug


class TagTests(unittest.TestCase):
    def test_notes_are_grouped_under_each_tag(self):
        trip = Note("trip", "Trip", "", ["travel", "food"])
        cafe = Note("cafe", "Cafe", "", ["food"])
        self.assertEqual(group_by_tag([trip, cafe]), {"food": [trip, cafe], "travel": [trip]})

    def test_slug_joins_words_with_dashes(self):
        self.assertEqual(tag_slug("road trip"), "tag-road-trip")
""")
    repo.write("docs/usage.md", r"""# Usage

- `notes build <source> <output>` turns every `*.md` file in `source` into an HTML page, writes `index.html`, and
  writes one `tag-<name>.html` page per tag listing its notes.
- `notes tags <source>` lists every tag with the number of notes that have it.

Front matter fields:

- `title`: the page title; defaults to the file name.
- `tags`: one tag or several separated by commas, for example `tags: travel` or `tags: travel, food`. Tags are
  case-insensitive.
""")
    repo.write("README.md", r"""# notes

A tiny static site builder for Markdown notes, with tag pages. See [usage](docs/usage.md).
""")
    repo.write("CHANGELOG.md", r"""# Changelog

## 0.2.0

- Tags in front matter, a page per tag and the `notes tags` command.

## 0.1.0

- Build pages and an index from Markdown notes.
""")
