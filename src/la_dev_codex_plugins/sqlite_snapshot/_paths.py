"""Path identity and staging rules for single-file SQLite snapshots."""

import contextlib
import os
import pathlib
import stat
import unicodedata
import uuid
from typing import NamedTuple

from .. import _filesystem as filesystem
from . import _policy as policy

SIDECARS = ("-journal", "-wal", "-shm")
_DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def identity(value):
    """Return a filesystem object's device and inode."""
    return value.st_dev, value.st_ino


def fingerprint(value):
    """Return file state that changes when staged bytes or permissions change."""
    return (*identity(value), value.st_uid, value.st_gid, value.st_mode, value.st_nlink, value.st_size, value.st_mtime_ns, value.st_ctime_ns)


class Location(NamedTuple):
    """An explicit file name with its actual, pinned parent directory."""

    supplied: str
    parent: pathlib.Path
    fd: int
    name: str

    @property
    def path(self):
        """Path spelling passed to SQLite's pathname-based API."""
        return self.parent / self.name

    def verify(self):
        """Recheck the supplied and resolved directory entry identities."""
        expected = identity(os.fstat(self.fd))
        if identity(os.stat(self.supplied)) != expected or identity(self.parent.stat()) != expected:  # noqa: PTH116 - preserve actual traversal
            raise policy.SnapshotError("Database directory moved or was replaced: {!r}".format(self.supplied))

    def stat(self, suffix=""):
        """Inspect the named entry without following a final symlink."""
        try:
            return os.stat(self.name + suffix, dir_fd=self.fd, follow_symlinks=False)
        except FileNotFoundError:
            return None


@contextlib.contextmanager
def location(value, budget):
    """Resolve and pin the parent without normalizing the supplied traversal."""
    budget.check()
    try:
        path = filesystem.coerce_text_path(value)
    except filesystem.PathCoercionError as error:
        raise policy.SnapshotError(str(error)) from error
    if not path or "\x00" in path:
        raise policy.SnapshotError("An explicit database file path is required")
    parent, name = os.path.split(path)
    if name in ("", ".", ".."):
        raise policy.SnapshotError("An explicit database file path is required")
    parent = parent or "."
    supplied = os.stat(parent)  # noqa: PTH116 - preserve actual traversal
    try:
        resolved = pathlib.Path(parent).resolve(strict=True)
    except RuntimeError as error:
        raise policy.SnapshotError("Cannot resolve database directory: {!r}".format(parent)) from error
    fd = os.open(str(resolved), _DIRECTORY)
    try:
        if identity(os.fstat(fd)) != identity(supplied):
            raise policy.SnapshotError("Database directory changed while opening")
        result = Location(parent, resolved, fd, name)
        result.verify()
        yield result
    finally:
        os.close(fd)


def _require_regular(value, description):
    if value is None or not stat.S_ISREG(value.st_mode):
        raise policy.SnapshotError("Expected a regular file for {}".format(description))


def source_identity(source):
    """Inspect the source's directory entry without opening the database."""
    source.verify()
    before = source.stat()
    _require_regular(before, "the SQLite source")
    named = identity(before)
    verify_source(source, named)
    return named


def verify_header(source, expected):
    """Check the header in the isolated worker before SQLite opens the file."""
    fd = os.open(source.name, _READ, dir_fd=source.fd)
    try:
        opened = os.fstat(fd)
        _require_regular(opened, "the SQLite source")
        if identity(opened) != expected or opened.st_nlink != 1 or os.read(fd, 16) != b"SQLite format 3\x00":
            raise policy.SnapshotError("Source changed during inspection or lacks a SQLite header")
    finally:
        os.close(fd)


def verify_source(source, expected):
    """Reject source replacement while allowing SQLite's ordinary journal activity."""
    source.verify()
    current = source.stat()
    _require_regular(current, "the SQLite source")
    if identity(current) != expected:
        raise policy.SnapshotError("SQLite source was replaced during snapshot")
    if current.st_nlink != 1:
        raise policy.SnapshotError("SQLite snapshots require a singly linked source so its journal names are unambiguous")
    for suffix in SIDECARS:
        sidecar = source.stat(suffix)
        if sidecar is not None:
            _require_regular(sidecar, "SQLite source sidecar {!r}".format(suffix))
            if suffix == "-shm" and sidecar.st_nlink != 1:
                raise policy.SnapshotError("SQLite snapshots require a singly linked source WAL index")


def require_distinct(source, output):
    """Keep the supplied output separate from the source database family."""
    if identity(os.fstat(source.fd)) != identity(os.fstat(output.fd)):
        return
    left = unicodedata.normalize("NFC", source.name).casefold()
    right = unicodedata.normalize("NFC", output.name).casefold()
    if left == right or any(left + suffix == right or right + suffix == left for suffix in SIDECARS):
        raise policy.SnapshotError("Snapshot output must be separate from the SQLite source file and its sidecars")


def require_empty_family(output, main=False):
    """Refuse any pre-existing output or staged database sidecar."""
    output.verify()
    for suffix in ("", *SIDECARS) if main else SIDECARS:
        if output.stat(suffix) is not None:
            raise policy.SnapshotError("Snapshot output or sidecar already exists: {!r}".format(str(output.path) + suffix))


def clear_closed_staging_shm(staged):
    """Discard an owned WAL index left by a closed rollback-mode connection."""
    staged.verify()
    for suffix in ("-journal", "-wal"):
        if staged.stat(suffix) is not None:
            raise policy.SnapshotError("Unexpected SQLite recovery sidecar: {!r}".format(str(staged.path) + suffix))
    shm = staged.stat("-shm")
    if shm is not None:
        _require_regular(shm, "the staging SQLite shared-memory sidecar")
        if shm.st_uid != os.getuid() or shm.st_nlink != 1:
            raise policy.SnapshotError("Expected an owned, single-link staging SQLite shared-memory sidecar")
        os.unlink(staged.name + "-shm", dir_fd=staged.fd)
    require_empty_family(staged)


def check_staging(staged, expected, empty=False):
    """Verify ownership and the same inode before using or accepting staging."""
    staged.verify()
    value = staged.stat()
    _require_regular(value, "the staging database")
    if identity(value) != expected or value.st_uid != os.getuid() or value.st_nlink != 1 or stat.S_IMODE(value.st_mode) != 0o600 or (empty and value.st_size):
        raise policy.SnapshotError("Expected the same owned, single-link mode 0600 staging file" + (" with no data" if empty else ""))
    return value


def sync_staging(staged, expected):
    """Sync the accepted staging database without following a substituted name."""
    value = check_staging(staged, expected)
    fd = os.open(staged.name, _READ, dir_fd=staged.fd)
    try:
        if fingerprint(os.fstat(fd)) != fingerprint(value):
            raise policy.SnapshotError("Staging database changed while opening for sync")
        os.fsync(fd)
        if fingerprint(check_staging(staged, expected)) != fingerprint(value):
            raise policy.SnapshotError("Staging database changed during sync")
    finally:
        os.close(fd)
    return value.st_size


def _remove_stage(output, stage_dir, stage_fd, expected_file):
    stage_state = os.stat(stage_dir, dir_fd=output.fd, follow_symlinks=False)
    if identity(stage_state) != identity(os.fstat(stage_fd)):
        raise policy.SnapshotError("Snapshot staging directory changed before cleanup")
    for name in os.listdir(stage_fd):  # noqa: PTH208 - enumerate the pinned descriptor on Python 3.6
        value = os.stat(name, dir_fd=stage_fd, follow_symlinks=False)
        if (
            name not in ("snapshot.db", *("snapshot.db" + suffix for suffix in SIDECARS))
            or not stat.S_ISREG(value.st_mode)
            or value.st_uid != os.getuid()
            or (name == "snapshot.db" and expected_file is not None and identity(value) != expected_file)
            or (name != "snapshot.db" and value.st_nlink != 1)
        ):
            raise policy.SnapshotError("Unknown staging entry was preserved: {!r}".format(name))
        os.unlink(name, dir_fd=stage_fd)
    os.rmdir(stage_dir, dir_fd=output.fd)


class Publication:
    """Track whether the no-clobber publication boundary has been crossed."""

    def __init__(self, output):
        self.output = output
        self.published = False

    def publish(self, staged):
        """Link the closed verified staging file at the requested new path."""
        expected = identity(staged.stat())
        try:
            os.link(staged.name, self.output.name, src_dir_fd=staged.fd, dst_dir_fd=self.output.fd, follow_symlinks=False)
        except KeyboardInterrupt as error:
            actual = self.output.stat()
            self.published = actual is not None and identity(actual) == expected
            if self.published:
                raise policy.SnapshotPublishedError("Snapshot was published before interruption: {!r}".format(str(self.output.path))) from error
            raise
        self.published = True


@contextlib.contextmanager
def private_stage(output, publication):
    """Allocate and later remove one private staging directory beside the output."""
    stage_dir = ".la-dev-sqlite-snapshot-" + uuid.uuid4().hex
    stage_fd = None
    expected = None
    os.mkdir(stage_dir, 0o700, dir_fd=output.fd)
    try:
        stage_fd = os.open(stage_dir, _DIRECTORY, dir_fd=output.fd)
        os.fchmod(stage_fd, 0o700)
        info = os.fstat(stage_fd)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise policy.SnapshotError("Snapshot staging directory must be owned and mode 0700")
        parent = output.parent / stage_dir
        staged = Location(str(parent), parent, stage_fd, "snapshot.db")
        fd = os.open(staged.name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=stage_fd)
        try:
            expected = identity(os.fstat(fd))
            os.fchmod(fd, 0o600)
        finally:
            os.close(fd)
        yield staged, expected
    except BaseException as error:
        _clean_stage(output, publication, stage_dir, stage_fd, expected, error)
        raise
    else:
        _clean_stage(output, publication, stage_dir, stage_fd, expected, None)


def _clean_stage(output, publication, stage_dir, stage_fd, expected, primary):
    try:
        try:
            if stage_fd is None:
                os.rmdir(stage_dir, dir_fd=output.fd)
            else:
                _remove_stage(output, stage_dir, stage_fd, expected)
        finally:
            try:
                if stage_fd is not None:
                    os.close(stage_fd)
            finally:
                if publication.published:
                    os.fsync(output.fd)
    except (OSError, KeyboardInterrupt, policy.SnapshotError) as error:
        detail = str(error) or type(error).__name__
        interrupted = isinstance(primary, (KeyboardInterrupt, policy.SnapshotCancelled)) or isinstance(error, KeyboardInterrupt)
        if publication.published:
            message = "Snapshot was published at {!r}. Final cleanup or sync failed: {}".format(str(output.path), detail)
            if interrupted and not isinstance(primary, policy.SnapshotPublishedError):
                raise policy.SnapshotCancelled(message) from (primary or error)
            raise policy.SnapshotPublishedError(message) from error
        message = "Snapshot staging cleanup failed at {!r}: {}".format(str(output.parent / stage_dir), detail)
        if interrupted:
            raise policy.SnapshotCancelled("Snapshot interrupted. " + message) from (primary or error)
        if isinstance(primary, policy.SnapshotError):
            raise type(primary)("{}. {}".format(primary, message)) from primary
        raise policy.SnapshotError(message) from error
