"""Tests for the Bible text to JSON converter."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

import bible_to_json as converter  # noqa: E402


HEADER = (
    "World English Bible\n"
    "World English Bible - https://worldenglish.bible/\n"
    "Free from https://blessedtxts.com\n"
    "\n"
)


class BookNameTests(unittest.TestCase):
    def test_slug_to_book_name(self) -> None:
        cases = {
            "genesis": "Genesis",
            "1-corinthians": "1 Corinthians",
            "2-kings": "2 Kings",
            "3-john": "3 John",
            "song-of-solomon": "Song of Solomon",
        }
        for alias, expected in cases.items():
            with self.subTest(alias=alias):
                self.assertEqual(converter.slug_to_book_name(alias), expected)


class ParseChapterTests(unittest.TestCase):
    def make_chapter(self, root: Path, testament: str, alias: str, chapter: int,
                     lines: list[str]) -> Path:
        directory = root / "bible_txt" / testament / alias
        directory.mkdir(parents=True, exist_ok=True)
        book = converter.slug_to_book_name(alias)
        path = directory / f"{chapter}.txt"
        path.write_text(
            HEADER + "".join(f"{book} {chapter}:{number}\t{text}\n" for number, text in lines),
            encoding="utf-8",
        )
        return path

    def test_complex_book_names(self) -> None:
        for alias, name in (("1-corinthians", "1 Corinthians"), ("2-kings", "2 Kings")):
            with self.subTest(alias=alias), tempfile.TemporaryDirectory() as tmp:
                path = self.make_chapter(
                    Path(tmp), "new_testament", alias, 1, [(1, "First verse.")]
                )
                data = converter.parse_chapter(path)
                self.assertEqual(data["book"], name)
                self.assertEqual(data["req_alias"], alias)
                self.assertEqual(data["chapter"], 1)
                self.assertEqual(data["contents"], [{"verse": 1, "line": "First verse."}])

    def test_preserves_source_verse_numbers_and_unicode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.make_chapter(
                Path(tmp),
                "new_testament",
                "acts",
                15,
                [(33, "Then Paul said."), (35, "And he stayed there.")],
            )
            path.write_text(
                HEADER
                + "Acts 15:33\tThen Paul said.\n"
                + "Acts 15:35\tGod’s Spirit was there.\n",
                encoding="utf-8",
            )
            data = converter.parse_chapter(path)
            self.assertEqual([verse["verse"] for verse in data["contents"]], [33, 35])
            self.assertIn("God’s", data["contents"][1]["line"])

    def test_rejects_wrong_chapter_label(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "bible_txt" / "old_testament" / "genesis"
            directory.mkdir(parents=True)
            path = directory / "1.txt"
            path.write_text(HEADER + "Genesis 2:1\tWrong chapter.\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match"):
                converter.parse_chapter(path)

    def test_rejects_wrong_book_label(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "bible_txt" / "new_testament" / "1-corinthians"
            directory.mkdir(parents=True)
            path = directory / "1.txt"
            path.write_text(HEADER + "2 Corinthians 1:1\tWrong book.\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match"):
                converter.parse_chapter(path)


class ConvertTests(unittest.TestCase):
    def test_converts_selected_books_into_mirrored_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "bible_txt"
            output = root / "json_dat"

            for testament, alias, chapter in (
                ("old_testament", "genesis", 1),
                ("new_testament", "1-corinthians", 1),
                ("old_testament", "2-kings", 2),
            ):
                directory = source / testament / alias
                directory.mkdir(parents=True, exist_ok=True)
                book = converter.slug_to_book_name(alias)
                (directory / f"{chapter}.txt").write_text(
                    HEADER + f"{book} {chapter}:1\tVerse one.\n",
                    encoding="utf-8",
                )

            written = converter.convert(source=source, output=output)

            self.assertEqual(
                [path.relative_to(output).as_posix() for path in written],
                [
                    "new_testament/1-corinthians/1.json",
                    "old_testament/2-kings/2.json",
                    "old_testament/genesis/1.json",
                ],
            )
            for path in written:
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(data["contents"], [{"verse": 1, "line": "Verse one."}])

    def test_filters_and_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "bible_txt"
            output = root / "json_dat"
            directory = source / "old_testament" / "2-kings"
            directory.mkdir(parents=True)
            for chapter in (1, 2):
                (directory / f"{chapter}.txt").write_text(
                    HEADER + f"2 Kings {chapter}:1\tVerse one.\n", encoding="utf-8"
                )

            paths = converter.convert(
                source=source,
                output=output,
                testament="old_testament",
                book="2-kings",
                chapter=2,
                dry_run=True,
            )
            self.assertEqual([path.name for path in paths], ["2.json"])
            self.assertFalse(output.exists())

            paths = converter.convert(
                source=source, output=output, book="2-kings", chapter=2
            )
            self.assertEqual([path.name for path in paths], ["2.json"])
            data = json.loads(paths[0].read_text(encoding="utf-8"))
            self.assertEqual(data["book"], "2 Kings")
            self.assertEqual(data["req_alias"], "2-kings")
            self.assertEqual(data["chapter"], 2)


if __name__ == "__main__":
    unittest.main()
