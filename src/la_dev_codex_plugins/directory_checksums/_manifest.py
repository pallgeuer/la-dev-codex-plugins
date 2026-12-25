"""Streaming codec for the portable gzip JSON Lines manifest."""

import gzip
import json
import os
import re
from typing import FrozenSet, NamedTuple

from . import _models as models

FORMAT = "la-dev-directory-checksums"
MAX_LINE = 1024 * 1024
MAX_DIGITS = 32
MAX_COUNT = 10**MAX_DIGITS - 1
DIGEST = re.compile(r"[0-9a-f]{64}")
INVALID_TEXT = re.compile(r"[\x00\ud800-\udc7f\udd00-\udfff]")
BYTE_ESCAPE = re.compile(r"[\udc80-\udcff]")
ENTRY_FIELDS = {
    "file": {"type", "path", "size", "sha256"},
    "directory": {"type", "path"},
    "symlink": {"type", "path", "target"},
}
SUMMARY_FIELDS = ("files", "directories", "symlinks", "bytes")


def portable_name(value):
    """Decode filesystem bytes as UTF-8 while preserving any undecodable bytes."""
    return os.fsencode(value).decode("utf-8", "surrogateescape")


def _decode_byte_escapes(value):
    """Canonicalize text containing POSIX byte escapes independently of the current locale."""
    return value.encode("utf-8", "surrogateescape").decode("utf-8", "surrogateescape")


def text(value):
    """Return whether text uses the canonical Unicode and POSIX byte spelling."""
    if not isinstance(value, str) or not value or INVALID_TEXT.search(value) is not None:
        return False
    if BYTE_ESCAPE.search(value) is not None:
        return _decode_byte_escapes(value) == value
    return True


def path_key(path):
    """Validate a relative path and return its component ordering key."""
    if not text(path):
        raise models.DirectoryChecksumError("Invalid manifest path: {!r}".format(path))
    key = tuple(path.split("/"))
    if any(part in {"", ".", ".."} for part in key):
        raise models.DirectoryChecksumError("Invalid manifest path: {!r}".format(path))
    return key


class Rules(NamedTuple):
    """Exact relative path and directory basename exclusions."""

    paths: FrozenSet[str]
    directory_names: FrozenSet[str]

    def excludes(self, path, name, is_directory):
        """Test one entry in traversal order."""
        return path in self.paths or (is_directory and name in self.directory_names)


def _exclusions(values):
    if isinstance(values, (str, bytes)):
        raise models.DirectoryChecksumError("Exclusions must be iterables of strings")
    try:
        return iter(values)
    except TypeError as error:
        raise models.DirectoryChecksumError("Exclusions must be iterables of strings") from error


def _filesystem_exclusions(values):
    for value in _exclusions(values):
        if isinstance(value, str) and BYTE_ESCAPE.search(value) is not None:
            yield _decode_byte_escapes(value)
        else:
            yield value


def scan_rules(paths, directory_names):
    """Canonicalize caller-supplied exclusions before constructing strict rules."""
    return make_rules(_filesystem_exclusions(paths), _filesystem_exclusions(directory_names))


def make_rules(paths, directory_names):
    """Validate canonical exclusion paths and directory names."""
    normalized_paths = set()
    normalized_names = set()
    for path in _exclusions(paths):
        path_key(path)
        normalized_paths.add(path)
    for name in _exclusions(directory_names):
        if len(path_key(name)) != 1:
            raise models.DirectoryChecksumError("Expected an excluded directory basename: {!r}".format(name))
        normalized_names.add(name)
    return Rules(frozenset(normalized_paths), frozenset(normalized_names))


def header(rules):
    """Render the canonical manifest header."""
    return {
        "type": "header",
        "format": FORMAT,
        "schema": 1,
        "algorithm": "SHA-256",
        "exclude_paths": sorted(rules.paths, key=path_key),
        "exclude_dir_names": sorted(rules.directory_names),
    }


def unique_object(items):
    """Reject duplicate JSON object keys."""
    value = {}
    for key, item in items:
        if key in value:
            raise models.DirectoryChecksumError("Duplicate manifest field: {!r}".format(key))
        value[key] = item
    return value


class _CheckedInput:
    """Poll cancellation even when gzip reads bytes that produce no records."""

    def __init__(self, raw, cancel):
        self.raw = raw
        self.cancel = cancel

    def read(self, size=-1):
        """Check cancellation before continuing compressed input."""
        models.check_cancel(self.cancel)
        return self.raw.read(size)

    def seek(self, offset, whence=0):
        """Forward a compressed-stream seek after checking cancellation."""
        models.check_cancel(self.cancel)
        return self.raw.seek(offset, whence)


class _StreamInput(_CheckedInput):
    """Adapt possibly fragmented binary reads for the gzip parser."""

    def read(self, size=-1):
        """Fill a requested span or reach EOF on the dedicated input stream."""
        value = self._read(size)
        if size < 0 or len(value) >= size or not value:
            return value
        result = bytearray(value)
        while len(result) < size:
            chunk = self._read(size - len(result))
            if not chunk:
                break
            result.extend(chunk)
        return bytes(result)

    def _read(self, size):
        try:
            value = super().read(size)
        except (TypeError, ValueError) as error:
            raise models.DirectoryChecksumError("Cannot read binary manifest input") from error
        if not isinstance(value, bytes):
            raise models.DirectoryChecksumError("Manifest input did not return bytes")
        return value


class _StreamOutput:
    """Complete each gzip write and suppress cleanup writes after failure."""

    def __init__(self, raw, cancel):
        self.raw = raw
        self.cancel = cancel
        self.aborted = False

    def write(self, data):
        """Return the full length or fail; gzip does not check write counts."""
        if self.aborted:
            return len(data)
        try:
            remaining = memoryview(data)
            while remaining:
                models.check_cancel(self.cancel)
                count = self.raw.write(remaining)
                if type(count) is not int or not 0 < count <= len(remaining):
                    raise models.DirectoryChecksumError("Manifest output did not accept bytes")
                remaining = remaining[count:]
            models.check_cancel(self.cancel)
        except (TypeError, ValueError) as error:
            self.aborted = True
            raise models.DirectoryChecksumError("Cannot write binary manifest output") from error
        except BaseException:
            self.aborted = True
            raise
        return len(data)

    def flush(self):
        """Flush bytes without taking ownership of the output."""
        models.check_cancel(self.cancel)
        try:
            self.raw.flush()
        except (TypeError, ValueError) as error:
            raise models.DirectoryChecksumError("Cannot flush binary manifest output") from error
        models.check_cancel(self.cancel)


def open_gzip(raw, cancel, streamed=False):
    """Open compressed manifest input and keep cancellation active through the trailer."""
    if streamed:
        raw = _StreamInput(raw, cancel)
    elif cancel is not None:
        raw = _CheckedInput(raw, cancel)
    return gzip.GzipFile(fileobj=raw, mode="rb")


def _integer(token):
    if token.startswith("-") or len(token) > MAX_DIGITS:
        raise models.DirectoryChecksumError("Manifest integers must have 1 to 32 decimal digits and be nonnegative")
    return int(token)


def _other_number(token):
    raise models.DirectoryChecksumError("Invalid manifest number: {!r}".format(token))


def line(stream):
    """Read one bounded ASCII JSON object terminated by LF."""
    raw = stream.readline(MAX_LINE + 1)
    if len(raw) > MAX_LINE:
        raise models.DirectoryChecksumError("Manifest record is too large")
    if not raw.endswith(b"\n"):
        raise models.DirectoryChecksumError("Manifest record or completion footer is truncated")
    try:
        value = json.loads(raw.decode("ascii"), object_pairs_hook=unique_object, parse_int=_integer, parse_float=_other_number, parse_constant=_other_number)
    except (ValueError, RecursionError) as error:
        raise models.DirectoryChecksumError("Invalid manifest JSON: {}".format(error)) from error
    if not isinstance(value, dict):
        raise models.DirectoryChecksumError("Expected a manifest object")
    return value


def write_line(stream, value):
    """Write one bounded, ASCII-escaped manifest record."""
    raw = (json.dumps(value, ensure_ascii=True, separators=(",", ":")) + "\n").encode("ascii")
    if len(raw) > MAX_LINE:
        raise models.DirectoryChecksumError("Manifest record is too large")
    stream.write(raw)


class Entries:
    """Validate order, parent relationships, entry fields, and running totals."""

    def __init__(self, rules):
        self.rules = rules
        self.previous = ()
        self.directories = []
        self.files = self.directory_count = self.symlinks = self.bytes = 0

    @property
    def summary(self):
        """Current counts for the validated prefix of the stream."""
        return models.ManifestSummary(self.files, self.directory_count, self.symlinks, self.bytes)

    def accept(self, value):
        """Validate one entry and advance the ordered state."""
        if not isinstance(value, dict):
            raise models.DirectoryChecksumError("Expected a manifest entry object")
        kind = value.get("type")
        if not isinstance(kind, str) or set(value) != ENTRY_FIELDS.get(kind):
            raise models.DirectoryChecksumError("Invalid manifest entry fields")
        key = path_key(value["path"])
        if key <= self.previous:
            raise models.DirectoryChecksumError("Duplicate or unordered manifest path: {!r}".format(value["path"]))
        parent_length = len(key) - 1
        if tuple(self.directories[:parent_length]) != key[:-1]:
            raise models.DirectoryChecksumError("Missing manifest directory for {!r}".format(value["path"]))
        del self.directories[parent_length:]
        if self.rules.excludes(value["path"], key[-1], kind == "directory"):
            raise models.DirectoryChecksumError("Manifest contains an excluded entry: {!r}".format(value["path"]))
        if kind == "directory":
            self.directories.append(key[-1])
            self.directory_count += 1
        elif kind == "file":
            size, digest = value["size"], value["sha256"]
            if type(size) is not int or not 0 <= size <= MAX_COUNT or not isinstance(digest, str) or DIGEST.fullmatch(digest) is None:
                raise models.DirectoryChecksumError("Invalid size or digest at {!r}".format(value["path"]))
            self.files += 1
            self.bytes += size
            if self.bytes > MAX_COUNT:
                raise models.DirectoryChecksumError("Total logical file bytes exceed the manifest limit")
        else:
            if not text(value["target"]):
                raise models.DirectoryChecksumError("Invalid symlink target at {!r}".format(value["path"]))
            self.symlinks += 1
        self.previous = key


class Reader:
    """Read and validate one complete portable manifest from a gzip stream."""

    def __init__(self, stream):
        value = line(stream)
        if (
            value.get("type") != "header"
            or value.get("format") != FORMAT
            or type(value.get("schema")) is not int
            or not isinstance(value.get("exclude_paths"), list)
            or not isinstance(value.get("exclude_dir_names"), list)
        ):
            raise models.DirectoryChecksumError("Unsupported directory checksum manifest")
        self.rules = make_rules(value["exclude_paths"], value["exclude_dir_names"])
        if value != header(self.rules):
            raise models.DirectoryChecksumError("Invalid or noncanonical manifest header")
        self.stream = stream
        self.checked = Entries(self.rules)

    @property
    def summary(self):
        """Counts accumulated by the reader."""
        return self.checked.summary

    def entries(self, cancel=None):
        """Yield validated entries, checking the footer and gzip end on exhaustion."""
        while True:
            models.check_cancel(cancel)
            value = line(self.stream)
            if value.get("type") == "footer":
                totals = value.get("counts")
                if (
                    set(value) != {"type", "counts"}
                    or not isinstance(totals, dict)
                    or any(type(count) is not int for count in totals.values())
                    or totals != dict(zip(SUMMARY_FIELDS, self.summary))
                    or self.stream.read(1)
                ):
                    raise models.DirectoryChecksumError("Invalid completion totals or trailing manifest data")
                return
            self.checked.accept(value)
            yield value


def _checked_rows(rows, cancel):
    models.check_cancel(cancel)
    pending = iter(rows)
    while True:
        models.check_cancel(cancel)
        try:
            value = next(pending)
        except StopIteration:
            return
        models.check_cancel(cancel)
        yield value


def write(raw, rules, rows, cancel=None, streamed=False):
    """Write validated records and their footer to a caller-owned binary file."""
    entries = Entries(rules)
    output = _StreamOutput(raw, cancel) if streamed else None
    with gzip.GzipFile(filename="", fileobj=output if output is not None else raw, mode="wb", mtime=0) as stream:
        try:
            write_line(stream, header(rules))
            for value in _checked_rows(rows, cancel):
                entries.accept(value)
                write_line(stream, value)
            models.check_cancel(cancel)
            write_line(stream, {"type": "footer", "counts": dict(zip(SUMMARY_FIELDS, entries.summary))})
        except BaseException:
            if output is not None:
                output.aborted = True
            raise
    if output is not None:
        output.flush()
    return entries.summary
