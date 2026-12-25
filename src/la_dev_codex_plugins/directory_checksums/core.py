"""Public directory manifest operations."""

import contextlib
import functools
import io
import os
import stat
import tempfile
import zlib

from . import _files as files
from . import _manifest as manifest_codec
from . import _models as models
from . import _scan as scan


def _operation(function):
    @functools.wraps(function)
    def run(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except (OSError, EOFError, UnicodeError, zlib.error) as error:
            raise models.DirectoryChecksumError(str(error)) from error

    return run


def _jobs(jobs):
    if type(jobs) is not int or not 1 <= jobs <= 32:
        raise models.DirectoryChecksumError("Worker count must be between 1 and 32")


def _inspect(raw, cancel, on_entry=None, streamed=False):
    with manifest_codec.open_gzip(raw, cancel, streamed=streamed) as stream:
        reader = manifest_codec.Reader(stream)
        for entry in reader.entries(cancel):
            if on_entry is not None:
                on_entry(entry)
        models.check_cancel(cancel)
        return reader


def _validate(raw, cancel):
    return _inspect(raw, cancel).summary


def _scan(root, rules, jobs, cancel, parent=None, on_progress=None):
    forbidden = models.identity(os.fstat(parent.fd)) if parent is not None else None
    with contextlib.closing(scan.entries(root.fd, rules, jobs, cancel, forbidden, on_progress)) as rows:
        yield from rows
    root.verify()


def _compare(expected, observed, callback, cancel):
    expected = ((row["path"].split("/"), row) for row in expected)
    observed = ((row["path"].split("/"), row) for row in observed)
    old = next(expected, None)
    new = next(observed, None)
    added = missing = changed = 0
    while old is not None or new is not None:
        models.check_cancel(cancel)
        if old is not None and (new is None or old[0] < new[0]):
            missing += 1
            if callback is not None:
                callback(models.Difference("missing", old[1]["path"], old[1], None))
            old = next(expected, None)
        elif new is not None and (old is None or new[0] < old[0]):
            added += 1
            if callback is not None:
                callback(models.Difference("added", new[1]["path"], None, new[1]))
            new = next(observed, None)
        elif old is not None and new is not None:
            if old != new:
                changed += 1
                if callback is not None:
                    callback(models.Difference("changed", new[1]["path"], old[1], new[1]))
            old = next(expected, None)
            new = next(observed, None)
    models.check_cancel(cancel)
    return models.ComparisonResult(added, missing, changed)


def _compare_readers(expected, observed, callback, cancel):
    if expected.rules != observed.rules:
        raise models.DirectoryChecksumError("Saved manifests have different exclusion rules")
    return _compare(expected.entries(cancel), observed.entries(cancel), callback, cancel)


@_operation
def stream_manifest(root, output, *, exclude_paths=(), exclude_dir_names=(), jobs=1, on_progress=None, cancel=None):
    """Scan root and write a provisional gzip manifest to a caller-owned binary stream.

    Use a pipe, socket, or memory buffer. Use create_manifest for a regular file.
    The completion footer is written only after scanning and root checks succeed.
    """
    _jobs(jobs)
    rules = manifest_codec.scan_rules(exclude_paths, exclude_dir_names)
    models.check_cancel(cancel)
    if isinstance(output, tempfile.SpooledTemporaryFile):
        raise models.DirectoryChecksumError("Use a non-spooling output for a streamed scan")
    try:
        fd = output.fileno()
    except (AttributeError, io.UnsupportedOperation):
        fd = None
    except ValueError as error:
        raise models.DirectoryChecksumError("Manifest output is closed") from error
    if fd is not None and stat.S_ISREG(os.fstat(fd).st_mode):
        raise models.DirectoryChecksumError("Use create_manifest to scan directly to a regular file")
    with files.directory(files.text_path(root)) as source, contextlib.closing(_scan(source, rules, jobs, cancel, on_progress=on_progress)) as rows:
        return manifest_codec.write(output, rules, rows, cancel, streamed=True)


@_operation
def write_manifest_entries(output, entries, *, exclude_paths=(), exclude_dir_names=(), cancel=None):
    """Encode an ordered stream of supplied records as a provisional gzip manifest."""
    rules = manifest_codec.scan_rules(exclude_paths, exclude_dir_names)
    models.check_cancel(cancel)
    return manifest_codec.write(output, rules, entries, cancel, streamed=True)


@_operation
def inspect_manifest_stream(source, *, on_entry=None, cancel=None):
    """Validate a caller-owned gzip stream, reporting each provisional entry if requested."""
    models.check_cancel(cancel)
    reader = _inspect(source, cancel, on_entry, streamed=True)
    return models.ManifestStreamInfo(tuple(sorted(reader.rules.paths, key=manifest_codec.path_key)), tuple(sorted(reader.rules.directory_names)), reader.summary)


@_operation
def compare_manifest_streams(expected, observed, *, on_difference=None, cancel=None):
    """Compare two caller-owned gzip streams through their validated completion footers."""
    models.check_cancel(cancel)
    with manifest_codec.open_gzip(expected, cancel, streamed=True) as left, manifest_codec.open_gzip(observed, cancel, streamed=True) as right:
        return _compare_readers(manifest_codec.Reader(left), manifest_codec.Reader(right), on_difference, cancel)


@_operation
def create_manifest(root, output, *, exclude_paths=(), exclude_dir_names=(), jobs=1, replace=False, cancel=None):
    """Scan root and publish a complete manifest outside it, returning its totals.

    The output must be a new path unless replace is set. Cancellation is an optional
    threading.Event. Exclusions accept canonical text and POSIX byte escapes. Relative paths match exactly and directory names match at any depth.
    """
    _jobs(jobs)
    rules = manifest_codec.scan_rules(exclude_paths, exclude_dir_names)
    models.check_cancel(cancel)
    with files.directory(files.text_path(root)) as source, files.manifest_location(output) as (parent, name):
        files.require_outside(source, parent)

        def fill(raw):
            with contextlib.closing(_scan(source, rules, jobs, cancel, parent)) as rows:
                return manifest_codec.write(raw, rules, rows, cancel)

        def recheck_locations():
            files.require_outside(source, parent)

        return files.publish(parent, name, replace, fill, lambda raw: _validate(raw, cancel), recheck_locations, cancel)


@_operation
def verify_manifest(root, manifest, *, jobs=1, on_difference=None, cancel=None):
    """Compare a live tree with a saved manifest using its recorded exclusions.

    on_difference optionally receives each Difference as it is found. Callbacks are
    provisional until this function returns successfully.
    """
    _jobs(jobs)
    models.check_cancel(cancel)
    with files.directory(files.text_path(root)) as source, files.manifest_location(manifest) as (parent, name):
        files.require_outside(source, parent)
        with files.open_manifest(parent, name) as (raw, verify):
            _validate(raw, cancel)
            verify()
            raw.seek(0)
            with manifest_codec.open_gzip(raw, cancel) as stream:
                reader = manifest_codec.Reader(stream)
                with contextlib.closing(_scan(source, reader.rules, jobs, cancel, parent)) as live:
                    result = _compare(reader.entries(cancel), live, on_difference, cancel)
            verify()
            files.require_outside(source, parent)
            models.check_cancel(cancel)
            return result


@_operation
def compare_manifests(expected, observed, *, on_difference=None, cancel=None):
    """Compare two saved manifests with the same exclusions, without opening a tree.

    on_difference optionally receives each Difference as it is found. Callbacks are
    provisional until this function returns successfully.
    """
    models.check_cancel(cancel)
    with contextlib.ExitStack() as stack:
        readers_and_checks = []
        for path in (expected, observed):
            parent, name = stack.enter_context(files.manifest_location(path))
            raw, verify = stack.enter_context(files.open_manifest(parent, name))
            stream = stack.enter_context(manifest_codec.open_gzip(raw, cancel))
            readers_and_checks.append((manifest_codec.Reader(stream), verify))
        (left, check_left), (right, check_right) = readers_and_checks
        result = _compare_readers(left, right, on_difference, cancel)
        check_left()
        check_right()
        models.check_cancel(cancel)
        return result
