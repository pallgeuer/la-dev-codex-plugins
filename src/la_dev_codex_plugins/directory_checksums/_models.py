"""Public result types and internal scan state."""

import os
from typing import NamedTuple, Optional


class DirectoryChecksumError(Exception):
    """The operation could not establish a complete result."""


class ChecksumCancelled(DirectoryChecksumError):
    """The caller cancelled the operation before it completed."""


class ManifestSummary(NamedTuple):
    """Entry counts and total logical file bytes."""

    files: int
    directories: int
    symlinks: int
    bytes: int


class ManifestScanProgress(NamedTuple):
    """Observed bytes read, completed regular files, and the last read path."""

    bytes_read: int
    files: int
    path: Optional[str]


class ManifestStreamInfo(NamedTuple):
    """Exclusion rules and totals from a fully validated manifest stream."""

    exclude_paths: tuple
    exclude_dir_names: tuple
    summary: ManifestSummary


class Difference(NamedTuple):
    """An added, missing, or changed relative path and its available records."""

    kind: str
    path: str
    expected: Optional[dict]
    observed: Optional[dict]


class ComparisonResult(NamedTuple):
    """Counts from a complete comparison."""

    added: int
    missing: int
    changed: int

    @property
    def matches(self):
        """Whether every recorded entry matched."""
        return not any(self)


def check_cancel(cancel):
    """Observe optional cooperative cancellation."""
    if cancel is not None and cancel.is_set():
        raise ChecksumCancelled("Operation cancelled")


def identity(value):
    """Return a filesystem object's device and inode."""
    return value.st_dev, value.st_ino


def fingerprint(value):
    """Return the identity and metadata used to detect intervening changes."""
    return (*identity(value), value.st_mode, value.st_uid, value.st_gid, value.st_nlink, value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def check_named(parent_fd, name, expected, display_path=None):
    """Check that the directory entry still names the inspected object and state."""
    if fingerprint(os.stat(name, dir_fd=parent_fd, follow_symlinks=False)) != expected:
        raise DirectoryChecksumError("File changed during the operation: {!r}".format(name if display_path is None else display_path))
