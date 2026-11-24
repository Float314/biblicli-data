# bible-to-json

Convert the per-chapter Bible text files in `bible_txt/` into per-chapter JSON
files in `json_dat/`. Uses only the Python standard library.

## Usage

From the repository root:

```sh
python3 bible-to-json/bible_to_json.py
```

That converts every chapter, including the Samaritan Bible directories. By
default, `--source` is `bible_txt/` and `--output` is `json_dat/` (relative to
the project's parent directory).

Useful options:

```sh
# Only one book (the directory alias is used)
python3 bible-to-json/bible_to_json.py --book 1-corinthians

# Only one testament, one book, one chapter
python3 bible-to-json/bible_to_json.py --testament new_testament --book 2-corinthians --chapter 1

# Preview without writing
python3 bible-to-json/bible_to_json.py --dry-run

# Custom directories
python3 bible-to-json/bible_to_json.py --source /path/to/bible_txt --output /path/to/json_dat
```

## Input / output

Input files look like `bible_txt/<testament>/<book>/<chapter>.txt` and contain
three license-header lines followed by tab-separated verses:

```text
1 Corinthians 1:1	Paul, called to be an apostle of Jesus Christ...
```

Book directory aliases with leading numbers and hyphens are handled, e.g.
`1-corinthians` becomes `"book": "1 Corinthians"` in the JSON. The alias is
kept in `"req_alias"`.

Output mirrors the input path with a `.json` extension:

```json
{
  "book": "1 Corinthians",
  "req_alias": "1-corinthians",
  "chapter": 1,
  "contents": [
    {
      "verse": 1,
      "line": "Paul, called to be an apostle of Jesus Christ..."
    }
  ]
}
```

Verse numbers are taken from the source text, so gaps in chapters such as Acts
15 are preserved instead of being renumbered. Malformed verse lines, wrong
book labels and chapter labels that disagree with the filename cause an error
with the offending file and line number.

## Tests

```sh
cd bible-to-json && python3 -m unittest discover -s tests -v
```
