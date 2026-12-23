#!/usr/bin/env python3
"""Check a CSV file for common data-quality problems.

Usage:
    python3 csv_check.py file.csv [--key COLUMN]

Reports row/column counts, duplicate rows, duplicate values in a key
column, empty cells per column, inconsistent date formats in date-like
columns, and mixed numeric/non-numeric values in mostly-numeric columns.

Exit codes: 0 = clean, 1 = issues found, 2 = usage or file error.
Standard library only; requires Python 3.9+.
"""

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict

DATE_PATTERNS = [
    ("YYYY-MM-DD", re.compile(r"^\d{4}-\d{2}-\d{2}$")),
    ("YYYY/MM/DD", re.compile(r"^\d{4}/\d{2}/\d{2}$")),
    ("DD/MM/YYYY", re.compile(r"^\d{2}/\d{2}/\d{4}$")),
    ("MM/DD/YYYY", re.compile(r"^\d{2}/\d{2}/\d{4}$")),
    ("DD-MM-YYYY", re.compile(r"^\d{2}-\d{2}-\d{4}$")),
    ("DD.MM.YYYY", re.compile(r"^\d{2}\.\d{2}\.\d{4}$")),
    ("YYYY-MM-DD HH:MM:SS", re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")),
]

# Slash dates are ambiguous (DD/MM vs MM/DD); treat them as one family so a
# consistent column of them is not flagged, but mixing families is.
DATE_FAMILIES = {
    "YYYY-MM-DD": "YYYY-MM-DD",
    "YYYY-MM-DD HH:MM:SS": "YYYY-MM-DD HH:MM:SS",
    "YYYY/MM/DD": "YYYY/MM/DD",
    "DD/MM/YYYY": "DD/MM/YYYY or MM/DD/YYYY",
    "MM/DD/YYYY": "DD/MM/YYYY or MM/DD/YYYY",
    "DD-MM-YYYY": "DD-MM-YYYY",
    "DD.MM.YYYY": "DD.MM.YYYY",
}


def date_format(value):
    """Return the name of the date format `value` matches, or None."""
    for name, pattern in DATE_PATTERNS:
        if pattern.match(value):
            return name
    return None


def is_number(value):
    try:
        float(value.replace(",", ""))
        return True
    except ValueError:
        return False


def load_rows(path):
    """Return (header, data_rows) or raise ValueError with a clear message."""
    try:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.reader(handle))
    except FileNotFoundError:
        raise ValueError(f"file not found: {path}")
    except IsADirectoryError:
        raise ValueError(f"not a file: {path}")
    except UnicodeDecodeError:
        raise ValueError(f"file is not valid UTF-8 text: {path}")
    except OSError as exc:
        raise ValueError(f"cannot read {path}: {exc.strerror or exc}")

    rows = [row for row in rows if row]  # drop fully blank lines
    if not rows:
        raise ValueError(f"file is empty: {path}")
    header, data = rows[0], rows[1:]
    return header, data


def check(header, data, key_column):
    """Return (issue_lines, issue_count). Row numbers are 1-based file lines,
    so the first data row is row 2."""
    issues = []
    width = len(header)

    # Ragged rows: pad short rows with empty strings, note long ones.
    normalized = []
    for offset, row in enumerate(data):
        line = offset + 2
        if len(row) != width:
            issues.append(
                f"Row {line}: has {len(row)} fields, header has {width}"
            )
            row = (row + [""] * width)[:width]
        normalized.append(row)

    # Duplicate full rows.
    seen = {}
    for offset, row in enumerate(normalized):
        line = offset + 2
        key = tuple(cell.strip() for cell in row)
        if key in seen:
            issues.append(f"Row {line}: duplicate of row {seen[key]}")
        else:
            seen[key] = line

    # Duplicate values in the key column.
    if key_column is not None:
        if key_column not in header:
            raise ValueError(
                f"key column {key_column!r} not in header: {', '.join(header)}"
            )
        index = header.index(key_column)
        values = defaultdict(list)
        for offset, row in enumerate(normalized):
            value = row[index].strip()
            if value:
                values[value].append(offset + 2)
        for value, lines in sorted(values.items()):
            if len(lines) > 1:
                joined = ", ".join(str(line) for line in lines)
                issues.append(
                    f"Column {key_column!r}: value {value!r} appears "
                    f"{len(lines)} times (rows {joined})"
                )

    # Per-column checks.
    for index, name in enumerate(header):
        cells = [(offset + 2, row[index].strip()) for offset, row in enumerate(normalized)]
        filled = [(line, value) for line, value in cells if value]

        empty_lines = [line for line, value in cells if not value]
        if empty_lines:
            shown = ", ".join(str(line) for line in empty_lines[:10])
            extra = f", ... (+{len(empty_lines) - 10} more)" if len(empty_lines) > 10 else ""
            issues.append(
                f"Column {name!r}: {len(empty_lines)} empty cell(s) "
                f"(rows {shown}{extra})"
            )

        if not filled:
            continue

        # Inconsistent date formats in date-like columns.
        formats = Counter()
        for _, value in filled:
            fmt = date_format(value)
            if fmt:
                formats[DATE_FAMILIES[fmt]] += 1
        date_like = sum(formats.values())
        if date_like >= max(2, len(filled) // 2) and len(formats) > 1:
            detail = ", ".join(f"{fam} x{count}" for fam, count in formats.most_common())
            issues.append(
                f"Column {name!r}: mixed date formats ({detail})"
            )

        # Mixed numeric / non-numeric in mostly-numeric columns.
        numeric = [(line, v) for line, v in filled if is_number(v)]
        non_numeric = [(line, v) for line, v in filled if not is_number(v)]
        if numeric and non_numeric and len(numeric) > len(non_numeric):
            examples = ", ".join(
                f"{value!r} (row {line})" for line, value in non_numeric[:5]
            )
            issues.append(
                f"Column {name!r}: mostly numeric ({len(numeric)}/{len(filled)}) "
                f"but has non-numeric value(s): {examples}"
            )

    return issues


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check a CSV file for common data-quality problems."
    )
    parser.add_argument("file", help="path to the CSV file to check")
    parser.add_argument(
        "--key",
        metavar="COLUMN",
        help="column that should contain unique values (e.g. an id)",
    )
    args = parser.parse_args(argv)

    try:
        header, data = load_rows(args.file)
        issues = check(header, data, args.key)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(f"File: {args.file}")
    print(f"Rows: {len(data)} data row(s), {len(header)} column(s): {', '.join(header)}")
    print()
    if not issues:
        print("No issues found. The file looks clean.")
        return 0
    print(f"Found {len(issues)} issue(s):")
    for issue in issues:
        print(f"  - {issue}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
