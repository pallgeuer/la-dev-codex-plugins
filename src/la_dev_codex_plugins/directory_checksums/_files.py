"""Resolve, pin, and publish the directory checksum tool's filesystem inputs."""

import contextlib
import fcntl
import os
import pathlib
import stat
import uuid
from typing import NamedTuple

from .. import _filesystem as filesystem
from . import _models as models
from . import _scan as scan


class Directory(NamedTuple):
    """The user-supplied spelling, resolved path, and open directory descriptor."""

    supplied: str
    resolved: pathlib.Path
    fd: int

    def verify(self):
        """Recheck that both paths still lead to this directory."""
        expected = models.identity(os.fstat(self.fd))
        if models.identity(os.stat(self.supplied)) != expected or models.identity(self.resolved.stat()) != expected:  # noqa: PTH116 - preserve the supplied path traversal
            raise models.DirectoryChecksumError("Directory moved or was replaced: {!r}".format(self.supplied))


def text_path(value):
    """Read a nonempty text path without normalizing its traversal."""
    try:
        path = filesystem.coerce_text_path(value)
    except filesystem.PathCoercionError as error:
        raise models.DirectoryChecksumError(str(error)) from error
    if not path or "\0" in path:
        raise models.DirectoryChecksumError("Expected a nonempty filesystem path")
    return path


@contextlib.contextmanager
def directory(supplied):
    """Resolve real user-directed traversal, then pin the physical directory."""
    original = os.stat(supplied)  # noqa: PTH116 - preserve the supplied path traversal
    try:
        resolved = pathlib.Path(supplied).resolve(strict=True)
    except RuntimeError as error:
        raise models.DirectoryChecksumError("Cannot resolve directory: {!r}".format(supplied)) from error
    fd = os.open(str(resolved), scan.DIRECTORY_FLAGS)
    try:
        if models.identity(original) != models.identity(os.fstat(fd)):
            raise models.DirectoryChecksumError("Directory changed while opening: {!r}".format(supplied))
        value = Directory(supplied, resolved, fd)
        value.verify()
        yield value
    finally:
        os.close(fd)


@contextlib.contextmanager
def manifest_location(path):
    """Pin the manifest's parent while leaving its final name unresolved."""
    parent, name = os.path.split(text_path(path))
    if name in {"", ".", ".."}:
        raise models.DirectoryChecksumError("Expected an explicit manifest file path")
    with directory(parent or ".") as location:
        yield location, name


def require_outside(root, parent):
    """Refuse a manifest parent inside the scan root, even after a directory move."""
    root.verify()
    parent.verify()
    source = models.identity(os.fstat(root.fd))
    cursor = os.dup(parent.fd)
    try:
        seen = set()
        while True:
            current = models.identity(os.fstat(cursor))
            if current == source:
                raise models.DirectoryChecksumError("Keep the manifest outside the scanned tree")
            if current in seen:
                raise models.DirectoryChecksumError("Cannot establish the manifest directory's ancestry")
            seen.add(current)
            ancestor = os.open("..", scan.DIRECTORY_FLAGS, dir_fd=cursor)
            os.close(cursor)
            cursor = ancestor
            if models.identity(os.fstat(cursor)) == current:
                break
    finally:
        os.close(cursor)
    root.verify()
    parent.verify()


def inspect(parent, name):
    """Return no-follow metadata for a named entry, or None if absent."""
    try:
        return os.stat(name, dir_fd=parent.fd, follow_symlinks=False)
    except FileNotFoundError:
        return None


def open_regular(parent, name, inspected):
    """Open and verify a regular file without following a substituted link."""
    if inspected is None or not stat.S_ISREG(inspected.st_mode):
        raise models.DirectoryChecksumError("Expected an existing regular manifest: {!r}".format(name))
    fd = os.open(name, scan.READ_FLAGS, dir_fd=parent.fd)
    try:
        if models.fingerprint(os.fstat(fd)) != models.fingerprint(inspected):
            raise models.DirectoryChecksumError("Manifest changed while opening: {!r}".format(name))
    except BaseException:
        os.close(fd)
        raise
    return fd


def _reader(fd):
    try:
        return os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise


@contextlib.contextmanager
def open_manifest(parent, name):
    """Yield a pinned binary reader and a function that checks input stability."""
    inspected = inspect(parent, name)
    fd = open_regular(parent, name, inspected)
    expected = models.fingerprint(inspected)

    def verify():
        parent.verify()
        if models.fingerprint(os.fstat(fd)) != expected:
            raise models.DirectoryChecksumError("Manifest contents changed: {!r}".format(name))
        models.check_named(parent.fd, name, expected)

    with _reader(fd) as stream:
        yield stream, verify


def _remove_pending(parent, name, owned):
    value = inspect(parent, name)
    if value is not None:
        if models.identity(value) != owned:
            raise models.DirectoryChecksumError("Temporary output was replaced and left in place: {!r}".format(name))
        os.unlink(name, dir_fd=parent.fd)


def _require_expected(parent, name, expected):
    value = inspect(parent, name)
    if expected is None:
        if value is not None:
            raise models.DirectoryChecksumError("Manifest already exists: {!r}".format(name))
    elif value is None or models.fingerprint(value) != expected:
        raise models.DirectoryChecksumError("Manifest changed before publication: {!r}".format(name))


def _open_replacement(stack, parent, name, replace, validate):
    value = inspect(parent, name)
    if value is None:
        return None
    if not replace:
        raise models.DirectoryChecksumError("Manifest already exists. Use --replace to replace it explicitly: {!r}".format(name))
    if not stat.S_ISREG(value.st_mode) or value.st_uid != os.getuid() or value.st_nlink != 1 or stat.S_IMODE(value.st_mode) != 0o600:
        raise models.DirectoryChecksumError("Replacement requires an owned, single-link regular manifest with mode 0600")
    previous = stack.enter_context(_reader(open_regular(parent, name, value)))
    try:
        fcntl.flock(previous.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as error:
        raise models.DirectoryChecksumError("Another process is replacing the manifest") from error
    expected = models.fingerprint(value)
    _require_expected(parent, name, expected)
    validate(previous)
    _require_expected(parent, name, expected)
    return expected


def publish(parent, name, replace, fill, validate, before_publish, cancel):
    """Fill and validate one private temporary manifest before atomic publication."""
    with contextlib.ExitStack() as stack:
        previous = _open_replacement(stack, parent, name, replace, validate)
        pending = ".la-dev-directory-checksums-{}.pending".format(uuid.uuid4().hex)
        owned = None
        attempted_publication = False
        published = False
        problem = None
        descriptor = None
        try:
            descriptor = os.open(pending, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent.fd)
            owned = models.identity(os.fstat(descriptor))
            output = os.fdopen(descriptor, "w+b")
            descriptor = None
            with output:
                fd = output.fileno()
                os.fchmod(fd, 0o600)
                summary = fill(output)
                output.flush()
                os.fsync(fd)
                pending_state = os.fstat(fd)
                expected = models.fingerprint(pending_state)
                if pending_state.st_nlink != 1 or pending_state.st_uid != os.getuid() or stat.S_IMODE(pending_state.st_mode) != 0o600:
                    raise models.DirectoryChecksumError("Temporary manifest ownership, mode, or link count changed")
                output.seek(0)
                if validate(output) != summary or models.fingerprint(os.fstat(fd)) != expected:
                    raise models.DirectoryChecksumError("Temporary manifest changed before publication")
                before_publish()
                models.check_named(parent.fd, pending, expected)
                _require_expected(parent, name, previous)
                models.check_cancel(cancel)
                attempted_publication = True
                if previous is None:
                    os.link(pending, name, src_dir_fd=parent.fd, dst_dir_fd=parent.fd, follow_symlinks=False)
                else:
                    os.replace(pending, name, src_dir_fd=parent.fd, dst_dir_fd=parent.fd)
                published = True
                models.check_cancel(cancel)
            return summary
        except BaseException as error:
            problem = error
            raise
        finally:
            failures = []
            publication_uncertain = False
            interrupted = isinstance(problem, (KeyboardInterrupt, models.ChecksumCancelled))
            if interrupted and attempted_publication and not published:
                try:
                    actual = inspect(parent, name)
                    published = actual is not None and models.identity(actual) == owned
                except (OSError, KeyboardInterrupt) as error:
                    publication_uncertain = True
                    failures.append(("Checking the published name", error))
            try:
                if descriptor is not None:
                    try:
                        if owned is None:
                            owned = models.identity(os.fstat(descriptor))
                    finally:
                        os.close(descriptor)
                _remove_pending(parent, pending, owned)
            except (OSError, KeyboardInterrupt, models.DirectoryChecksumError) as error:
                failures.append(("Cleaning up {!r}".format(str(parent.resolved / pending)), error))
            if published or publication_uncertain:
                try:
                    os.fsync(parent.fd)
                except (OSError, KeyboardInterrupt) as error:
                    failures.append(("Syncing the manifest directory", error))
            interrupted = interrupted or any(isinstance(error, KeyboardInterrupt) for _, error in failures)
            if failures:
                if published:
                    status = "Manifest published at {!r}".format(str(parent.resolved / name))
                elif publication_uncertain:
                    status = "Manifest publication status could not be verified"
                else:
                    status = "Manifest interrupted before publication" if interrupted else "Manifest staging failed"
                if problem is not None and str(problem):
                    status += ". " + str(problem)
                details = ". ".join("{} failed: {}".format(action, str(error) or type(error).__name__) for action, error in failures)
                error_type = models.ChecksumCancelled if interrupted else models.DirectoryChecksumError
                raise error_type(status + ". " + details) from (problem or failures[0][1])
            if published and interrupted:
                raise models.ChecksumCancelled("Interrupted after publishing manifest {!r}".format(str(parent.resolved / name))) from problem
            if published and isinstance(problem, (OSError, models.DirectoryChecksumError)):
                raise models.DirectoryChecksumError("Manifest published but closing its output failed: {}".format(problem)) from problem
