"""Failure-safe Markdown file operations."""

import collections
import errno
import os
import pathlib
import stat

from .. import _filesystem as filesystem
from . import formatter, models, row_order

PreparedTableSort = collections.namedtuple("PreparedTableSort", "path metadata original ordered")


def _coerce_path(path):
    try:
        value = filesystem.coerce_text_path(path)
    except filesystem.PathCoercionError as exc:
        raise models.MarkdownTableError("Invalid filesystem path") from exc
    return pathlib.Path(value)


def _lexical_absolute(path):
    return pathlib.Path(os.path.abspath(str(path)))  # noqa: PTH100 - lexical normalization must not resolve symlinks


def _symlink_after_open_failure(path):
    try:
        metadata = path.lstat()
    except OSError:
        return False
    return stat.S_ISLNK(metadata.st_mode)


def _read_text(path):
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_NONBLOCK"):
        raise models.MarkdownTableError("Safe nonblocking no-follow file opening is unavailable", path=path)
    descriptor = None
    try:
        descriptor = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as exc:
        if _symlink_after_open_failure(path):
            raise models.MarkdownTableError("Refusing final-component symbolic link", path=path) from exc
        raise models.MarkdownTableError("Cannot inspect file safely: {}".format(exc), path=path) from exc
    try:
        try:
            metadata = os.fstat(descriptor)
        except OSError as exc:
            raise models.MarkdownTableError("Cannot inspect opened file: {}".format(exc), path=path) from exc
        if not stat.S_ISREG(metadata.st_mode):
            raise models.MarkdownTableError("Expected a regular file", path=path)
        try:
            with os.fdopen(descriptor, "rb") as handle:
                descriptor = None
                data = handle.read()
        except OSError as exc:
            raise models.MarkdownTableError("Cannot read file: {}".format(exc), path=path) from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
    try:
        return data.decode("utf-8"), metadata
    except UnicodeDecodeError as exc:
        raise models.MarkdownTableError("File is not valid UTF-8: {}".format(exc), path=path) from exc


def _atomic_write(path, text, metadata, original=None, replaced_links=0):
    identity = (metadata.st_dev, metadata.st_ino)

    def verify_unchanged():
        if original is not None:
            try:
                latest, latest_metadata = _read_text(path)
            except models.MarkdownTableError as exc:
                raise OSError("Selected file changed after it was read") from exc
            if latest != original or not _same_sort_state(metadata, latest_metadata, replaced_links):
                raise OSError("Selected file changed after it was read")
            _require_no_access_acl(path)
        try:
            current = path.lstat()
        except OSError as exc:
            raise OSError("Selected file changed after it was read: {}".format(exc)) from exc
        if not stat.S_ISREG(current.st_mode) or (current.st_dev, current.st_ino) != identity:
            raise OSError("Selected file changed after it was read")
        if original is not None and not _same_sort_state(latest_metadata, current):
            raise OSError("Selected file changed after it was read")

    try:
        data = text.encode("utf-8")
        filesystem.atomic_write_bytes(path, data, ".la-dev-markdown-tables-", 0o600, final_mode=stat.S_IMODE(metadata.st_mode), before_replace=verify_unchanged)
    except UnicodeError as exc:
        raise models.MarkdownTableError("Cannot replace file atomically: {}".format(exc), path=path) from exc
    except filesystem.AtomicWriteError as exc:
        message = "Cannot replace file atomically: {}".format(exc.primary_error)
        if exc.cleanup_errors:
            message += "; temporary cleanup also failed: {}".format("; ".join(str(error) for error in exc.cleanup_errors))
        raise models.MarkdownTableError(message, path=path) from exc.primary_error


def _format_file(path):
    """Read and format one selected file without writing it."""
    selected = _lexical_absolute(_coerce_path(path))
    text, metadata = _read_text(selected)
    result = formatter.format_markdown_tables(text, path=str(selected))
    return selected, metadata, result


def format_markdown_tables_file(path, check=False):
    """Format every independently safe table in one regular UTF-8 file."""
    selected, metadata, result = _format_file(path)
    if result.changed and not check:
        _atomic_write(selected, result.text, metadata)
    return result


def normalize_markdown_tables_file(path, check=False):
    """Strictly normalize one file and return whether it changes."""
    selected, metadata, result = _format_file(path)
    if result.issues:
        first = result.issues[0]
        raise models.MarkdownTableError("Malformed Markdown table", path=selected, line_number=first.line_number, issues=result.issues, result=result)
    if result.changed and not check:
        _atomic_write(selected, result.text, metadata)
    return result.changed


def _sort_write_state(metadata):
    return metadata.st_dev, metadata.st_ino, metadata.st_uid, metadata.st_gid, metadata.st_mode, metadata.st_size, metadata.st_mtime_ns


def _same_sort_state(before, after, replaced_links=0):
    # Replacing a separately named hardlink changes the original inode's ctime and link count.
    return _sort_write_state(before) == _sort_write_state(after) and before.st_nlink == after.st_nlink + replaced_links and (replaced_links > 0 or before.st_ctime_ns == after.st_ctime_ns)


def _require_no_access_acl(path):
    if not hasattr(os, "listxattr"):
        return
    try:
        attributes = os.listxattr(path, follow_symlinks=False)
    except OSError as exc:
        if exc.errno not in {errno.ENOTSUP, errno.EOPNOTSUPP}:
            raise
        return
    if "system.posix_acl_access" in attributes:
        raise OSError("Refusing to replace a file with an extended POSIX access ACL")


def resolve_sort_target(path):
    """Resolve the directory entry without resolving the final file name."""
    parent, name = os.path.split(filesystem.coerce_text_path(path))
    if name in {"", ".", ".."}:
        raise models.MarkdownTableError("Expected an explicit Markdown file", path=path)
    parent = parent or "."
    try:
        supplied = os.stat(parent)  # noqa: PTH116 - validate the supplied traversal before pathlib normalization
        resolved = pathlib.Path(parent).resolve(strict=True)
        canonical = resolved.stat()
        if not stat.S_ISDIR(supplied.st_mode) or (supplied.st_dev, supplied.st_ino) != (canonical.st_dev, canonical.st_ino):
            raise OSError("Parent directory changed or is not a directory")
    except (OSError, RuntimeError) as exc:
        raise models.MarkdownTableError("Cannot resolve parent directory: {}".format(exc), path=path) from exc
    return resolved / name


def prepare_sort(selected, specs):
    """Read and validate a resolved Markdown file before any sort writes."""
    text, metadata = _read_text(selected)
    return PreparedTableSort(selected, metadata, text, row_order.sort_tables(text, selected, specs))


def check_distinct_sort_targets(prepared_files):
    """Verify that paths to a shared inode name separate directory entries."""
    directories = {}
    for prepared in prepared_files:
        parent = prepared.path.parent
        try:
            metadata = parent.stat()
            directories.setdefault((metadata.st_dev, metadata.st_ino), []).append(prepared.path)
        except OSError as exc:
            raise models.MarkdownTableError("Cannot inspect parent directory: {}".format(exc), path=parent) from exc
    for paths in directories.values():
        if len(paths) < 2:
            continue
        parent = paths[0].parent
        try:
            entries = {entry.name for entry in parent.iterdir()}
        except OSError as exc:
            raise models.MarkdownTableError("Cannot list directory entries: {}".format(exc), path=parent) from exc
        names = {path.name for path in paths}
        if len(names) != len(paths) or not names.issubset(entries):
            raise models.MarkdownTableError("Paths to a shared inode do not identify distinct directory entries; use each file's stored name", path=parent)


def check_sort_write_permissions(prepared):
    """Reject ACL-bearing targets before the CLI starts replacing files."""
    try:
        _require_no_access_acl(prepared.path)
    except OSError as exc:
        raise models.MarkdownTableError(str(exc), path=prepared.path) from exc


def write_sort(prepared, replaced_links=0):
    """Replace one prepared Markdown file if it still matches the input."""
    _atomic_write(prepared.path, prepared.ordered, prepared.metadata, original=prepared.original, replaced_links=replaced_links)
