# csv-check

A small command-line tool that checks a CSV file for common data-quality
problems before you import it, merge it, or hand it to someone else.

It reports:

- Row and column counts
- Duplicate rows, with their row numbers
- Duplicate values in a key column you choose (for example an `id`)
- Empty cells, per column
- Mixed date formats in columns that look like dates
  (for example `2026-01-05` next to `06/01/2026`)
- Non-numeric values hiding in mostly-numeric columns
  (for example `eighty` in a score column)
- Ragged rows that have more or fewer fields than the header

## Usage

```bash
python3 csv_check.py file.csv
python3 csv_check.py file.csv --key id
```

The `--key` option names a column whose values should be unique. Row numbers
in the report are file line numbers, so the first data row is row 2.

Exit codes make it easy to use in scripts:

| Code | Meaning |
| ---- | ------- |
| 0 | No issues found |
| 1 | Issues found |
| 2 | Usage or file error (missing file, empty file, unknown key column) |

## Example

The sample file in `examples/people.csv` has a few problems planted in it:

```bash
$ python3 csv_check.py examples/people.csv --key id
File: examples/people.csv
Rows: 6 data row(s), 5 column(s): id, name, city, joined, score

Found 5 issue(s):
  - Row 6: duplicate of row 3
  - Column 'id': value '2' appears 2 times (rows 3, 6)
  - Column 'joined': mixed date formats (YYYY-MM-DD x5, DD/MM/YYYY or MM/DD/YYYY x1)
  - Column 'score': 1 empty cell(s) (rows 5)
  - Column 'score': mostly numeric (4/5) but has non-numeric value(s): 'eighty' (row 7)
```

A clean file exits quietly:

```bash
$ python3 csv_check.py clean.csv --key id
File: clean.csv
Rows: 2 data row(s), 4 column(s): id, name, joined, score

No issues found. The file looks clean.
```

## Requirements

Python 3.9 or newer. No dependencies — standard library only.
