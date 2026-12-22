"""Public directory manifest operations."""

import contextlib
import functools
import os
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


def _validate(raw, cancel):
    with manifest_codec.open_gzip(raw, cancel) as stream:
        reader = manifest_codec.Reader(stream)
        for _entry in reader.entries(cancel):
            pass
        return reader.summary


def _scan(root, rules, jobs, cancel, parent):
    with contextlib.closing(scan.entries(root.fd, rules, jobs, cancel, models.identity(os.fstat(parent.fd)))) as rows:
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
        if left.rules != right.rules:
            raise models.DirectoryChecksumError("Saved manifests have different exclusion rules")
        result = _compare(left.entries(cancel), right.entries(cancel), on_difference, cancel)
        check_left()
        check_right()
        models.check_cancel(cancel)
        return result
