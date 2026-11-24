#!/usr/bin/env python3
"""Convert per-chapter Bible text files into per-chapter JSON files.

Input layout::

    bible_txt/<testament>/<book-alias>/<chapter>.txt

Output layout::

    json_dat/<testament>/<book-alias>/<chapter>.json

Each verse line in the input looks like ``1 Corinthians 1:1<TAB>text``.
The book alias is the directory name, so names such as ``1-corinthians`` and
``2-kings`` are handled both when locating files and when building the human
readable ``book`` field.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Iterable, Iterator

PROJECT_DIR = Path(__file__).resolve().parent
REPO_ROOT = PROJECT_DIR.parent
DEFAULT_SOURCE = REPO_ROOT / "bible_txt"
DEFAULT_OUTPUT = REPO_ROOT / "json_dat"

# e.g. "Genesis 1:1\tIn the beginning...", "2 Kings 5:1\tNaaman..."
VERSE_RE = re.compile(
    r"^\s*(?P<book>.+?)\s+(?P<chapter>\d+):(?P<verse>\d+)\s*\t\s*(?P<text>.*)$"
)

# Words that stay lowercase in a multi-word book name after the first word.
MINOR_WORDS = {"of", "and", "the", "to", "in"}


def slug_to_book_name(alias: str) -> str:
    """Turn a directory alias into a display name.

    ``genesis`` -> ``Genesis``
    ``1-corinthians`` -> ``1 Corinthians``
    ``song-of-solomon`` -> ``Song of Solomon``
    """
    words = [word for word in re.split(r"[-_]+", alias.strip()) if word]
    rendered: list[str] = []

    for index, word in enumerate(words):
        if word.isdigit():
            rendered.append(word)
        elif index > 0 and word.lower() in MINOR_WORDS:
            rendered.append(word.lower())
        else:
            rendered.append(word[:1].upper() + word[1:].lower())

    return " ".join(rendered)


def parse_chapter(path: Path) -> dict:
    """Parse one ``<chapter>.txt`` file into the JSON structure."""
    alias = path.parent.name
    expected_book = slug_to_book_name(alias)

    try:
        expected_chapter = int(path.stem)
    except ValueError as exc:
        raise ValueError(f"{path}: chapter filename must be a number") from exc

    contents: list[dict] = []

    for line_number, raw_line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not raw_line.strip():
            continue

        match = VERSE_RE.match(raw_line)
        if match is None:
            # License/source headers appear before the first verse only.
            if contents:
                raise ValueError(
                    f"{path}:{line_number}: cannot parse verse line: {raw_line!r}"
                )
            continue

        book = match.group("book").strip()
        if book.casefold() != expected_book.casefold():
            raise ValueError(
                f"{path}:{line_number}: book label {book!r} does not match "
                f"directory alias {alias!r} (expected {expected_book!r})"
            )

        chapter = int(match.group("chapter"))
        if chapter != expected_chapter:
            raise ValueError(
                f"{path}:{line_number}: chapter label {chapter} does not match "
                f"filename chapter {expected_chapter}"
            )

        text = match.group("text").strip()
        if not text:
            raise ValueError(f"{path}:{line_number}: empty verse text")

        # Keep the verse number from the source: some chapters legitimately
        # omit verses (e.g. Acts 15 goes from 33 to 35).
        contents.append({"verse": int(match.group("verse")), "line": text})

    if not contents:
        raise ValueError(f"{path}: no verses found")

    return {
        "book": expected_book,
        "req_alias": alias,
        "chapter": expected_chapter,
        "contents": contents,
    }


def iter_chapter_files(
    source: Path,
    testament: str | None = None,
    book: str | None = None,
    chapter: int | None = None,
) -> Iterator[Path]:
    """Yield chapter files in testament/book/chapter order, with filters."""
    chapters: list[Path] = []

    for path in source.glob("*/*/*.txt"):
        parts = path.relative_to(source).parts
        if len(parts) != 3:
            continue

        testament_alias, book_alias, filename = parts
        if testament is not None and testament_alias != testament:
            continue
        if book is not None and book_alias != book:
            continue
        if chapter is not None:
            try:
                if int(Path(filename).stem) != chapter:
                    continue
            except ValueError:
                continue

        chapters.append(path)

    def sort_key(path: Path) -> tuple[str, str, int]:
        testament_alias, book_alias, filename = path.relative_to(source).parts
        return testament_alias, book_alias, int(Path(filename).stem)

    yield from sorted(chapters, key=sort_key)


def convert(
    source: Path = DEFAULT_SOURCE,
    output: Path = DEFAULT_OUTPUT,
    testament: str | None = None,
    book: str | None = None,
    chapter: int | None = None,
    dry_run: bool = False,
) -> list[Path]:
    """Convert matching chapter files and return the output paths."""
    source = Path(source)
    output = Path(output)

    parsed: list[tuple[Path, dict]] = []
    for path in iter_chapter_files(source, testament, book, chapter):
        parsed.append((path, parse_chapter(path)))

    written: list[Path] = []
    for path, data in parsed:
        destination = output / path.relative_to(source).with_suffix(".json")
        if not dry_run:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        written.append(destination)

    return written


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert Bible chapter .txt files into .json files."
    )
    parser.add_argument(
        "--source", type=Path, default=DEFAULT_SOURCE, help="directory holding bible_txt"
    )
    parser.add_argument(
        "--output", type=Path, default=DEFAULT_OUTPUT, help="directory for JSON output"
    )
    parser.add_argument("--testament", help="only convert this testament (e.g. old_testament)")
    parser.add_argument("--book", help="only convert this book alias (e.g. 1-corinthians)")
    parser.add_argument("--chapter", type=int, help="only convert this chapter number")
    parser.add_argument(
        "--dry-run", action="store_true", help="list output paths without writing files"
    )
    args = parser.parse_args(argv)

    try:
        written = convert(
            source=args.source,
            output=args.output,
            testament=args.testament,
            book=args.book,
            chapter=args.chapter,
            dry_run=args.dry_run,
        )
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    verb = "Would write" if args.dry_run else "Wrote"
    print(f"{verb} {len(written)} JSON file(s) to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
