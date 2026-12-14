"""Stable row ordering for explicitly selected Markdown tables."""

import collections
import datetime
import decimal
import re

from . import models, parser

SortKey = collections.namedtuple("SortKey", "header mode descending")

_CODE_SPAN = re.compile(r"(\x60+)(?!\x60)(.*?)(?<!\x60)\1(?!\x60)")
_PATH_START = re.compile(r"(?:[A-Za-z0-9][A-Za-z0-9._-]*:)?(?:/|~/|\./|<[A-Za-z0-9][A-Za-z0-9_-]*>/)")
_DIGITS = re.compile(r"([0-9]+)")
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _code_text(span):
    text = parser._unescape_pipe(span.group(2))
    if text.startswith(" ") and text.endswith(" ") and text.strip(" "):
        return text[1:-1]
    return text


def _cell_text(cell):
    span = _CODE_SPAN.match(cell)
    if span is not None and span.end() == len(cell):
        return _code_text(span)
    return parser._unescape_pipe(cell)


def _primary_path(cell):
    """Validate a list of path code spans and return its first displayed path."""
    position = 0
    primary = None
    while True:
        span = _CODE_SPAN.match(cell, position)
        if span is None:
            raise ValueError("Expected comma-separated path code spans")
        path = _code_text(span)
        if not _PATH_START.match(path):
            raise ValueError("Expected a rooted path or a path with a named base")
        if primary is None:
            primary = path
        position = span.end()
        if position == len(cell):
            return primary
        if not cell.startswith(", ", position):
            raise ValueError("Expected comma-separated path code spans")
        position += 2


def _number(text):
    if text == "":
        return None
    if _NUMBER.fullmatch(text) is not None:
        try:
            value = decimal.Decimal(text)
        except decimal.InvalidOperation:
            pass
        else:
            if value.is_finite():
                return value
    raise ValueError("Expected a finite decimal number")


def _date(text):
    if text == "":
        return None
    if _DATE.fullmatch(text) is not None:
        try:
            return datetime.date(*(int(part) for part in text.split("-")))
        except ValueError:
            pass
    raise ValueError("Expected a valid Gregorian date in YYYY-MM-DD format")


def _digit_key(digits):
    significant = digits.lstrip("0") or "0"
    return len(significant), significant


def _natural(text):
    return tuple(_digit_key(part) if index % 2 else part for index, part in enumerate(_DIGITS.split(text.casefold())))


_COMPARISONS = {"text": str.casefold, "exact": str, "natural": _natural, "number": _number, "date": _date}
MODES = (*_COMPARISONS, "workspace-path")


def _row_key(row, column, spec, path):
    cell = row.cells[column]
    try:
        if spec.mode == "workspace-path":
            return _primary_path(cell).casefold()
        return _COMPARISONS[spec.mode](_cell_text(cell))
    except ValueError as exc:
        raise models.MarkdownTableError("Column {!r} ({}): {}".format(spec.header, spec.mode, exc), path=path, line_number=row.line_number) from exc


def _order_rows(source_lines, table, specs, lines, path):
    rows = []
    for row in table.rows:
        keys = tuple(_row_key(row, column, spec, path) for column, spec in zip(table.columns, specs))
        rows.append((keys, row.raw))
    for index in reversed(range(len(specs))):
        descending = specs[index].descending
        # Reverse the blank flag along with the value so typed blanks stay last.
        rows.sort(key=lambda row, index=index, descending=descending: ((row[0][index] is None) != descending, row[0][index]), reverse=descending)
    for index, (_, raw) in enumerate(rows, table.body_start):
        lines[index] = raw + source_lines[index].ending


def sort_tables(text, path, specs):
    """Validate and reorder matching table bodies without rewriting their rows."""
    headers = tuple(spec.header for spec in specs)
    source_lines, matches = parser._scan_sort_tables(text, path, headers)
    lines = [line.text + line.ending for line in source_lines]
    if not matches:
        raise models.MarkdownTableError("No top-level table has all requested headers: {}".format(", ".join(repr(header) for header in headers)), path=path)
    for table in matches:
        _order_rows(source_lines, table, specs, lines, path)
    return "".join(lines)
