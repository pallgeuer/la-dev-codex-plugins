"""Bounded, descriptor-relative enumeration and hashing of a live directory."""

import collections
import concurrent.futures
import hashlib
import os
import stat
import threading
import time
from typing import Iterator, NamedTuple, Optional, Tuple

from . import _manifest as manifest
from . import _models as models

CHUNK = 1024 * 1024
DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


class _Frame(NamedTuple):
    """The still-open directory, its sorted names, and the next name to visit."""

    fd: int
    path: str
    name: Optional[str]
    names: list
    remaining: Iterator[Tuple[str, str]]


class _Progress:
    """Collect measurements in workers and deliver snapshots on the scanner thread."""

    def __init__(self, callback):
        self.callback = callback
        self.lock = threading.Lock()
        self.bytes_read = 0
        self.path = None
        self.files = 0
        self.last = None

    def read(self, path, size):
        with self.lock:
            self.path = path
            self.bytes_read += size

    def completed(self):
        with self.lock:
            self.files += 1

    def report(self, final=False):
        now = time.monotonic()
        if not final and self.last is not None and now - self.last < 1:
            return
        with self.lock:
            observation = models.ManifestScanProgress(self.bytes_read, self.files, self.path)
        self.last = now
        self.callback(observation)


def _names(fd, prefix, rules, check):
    names = []
    for native in os.listdir(fd):  # noqa: PTH208 - enumerate the pinned descriptor on Python 3.6
        check()
        name = manifest.portable_name(native)
        path = prefix + "/" + name if prefix else name
        if path in rules.paths:
            continue
        if name in rules.directory_names and stat.S_ISDIR(os.stat(native, dir_fd=fd, follow_symlinks=False).st_mode):
            continue
        names.append((name, native))
    check()
    names.sort()
    return names


def _frame(fd, path, name, rules, check):
    names = _names(fd, path, rules, check)
    return _Frame(fd, path, name, names, iter(names))


class _HashJob:
    """Own a duplicated directory descriptor until submission or a worker claims it."""

    def __init__(self, fd):
        self.lock = threading.Lock()
        self.fd = os.dup(fd)  # type: Optional[int]

    def take(self):
        """Transfer ownership at most once, even if submission failed after queuing."""
        with self.lock:
            fd = self.fd
            self.fd = None
            return fd

    def close(self):
        """Close a descriptor that no worker has claimed."""
        fd = self.take()
        if fd is not None:
            os.close(fd)

    def run(self, name, path, original, check, progress):
        """Hash a file once this job has claimed its descriptor."""
        fd = self.take()
        if fd is None:
            raise models.ChecksumCancelled("Hashing job was cancelled before it started")
        try:
            result = _hash_file(fd, name, path, original, check, progress.read if progress is not None else None)
            if progress is not None:
                progress.completed()
            return result
        finally:
            os.close(fd)


def _hash_file(parent, name, path, original, check, report_read):
    try:
        check()
        fd = os.open(name, READ_FLAGS, dir_fd=parent)
        try:
            expected = models.fingerprint(original)
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or models.fingerprint(before) != expected:
                raise models.DirectoryChecksumError("File changed before reading: {!r}".format(path))
            digest = hashlib.sha256()
            remaining = before.st_size
            while remaining:
                check()
                data = os.read(fd, min(CHUNK, remaining))
                if not data:
                    raise models.DirectoryChecksumError("File shrank while reading: {!r}".format(path))
                digest.update(data)
                remaining -= len(data)
                if report_read is not None:
                    report_read(path, len(data))
            check()
            if os.read(fd, 1):
                raise models.DirectoryChecksumError("File has data beyond its reported size: {!r}".format(path))
            if models.fingerprint(os.fstat(fd)) != expected:
                raise models.DirectoryChecksumError("File changed while reading: {!r}".format(path))
            models.check_named(parent, name, expected, path)
        finally:
            os.close(fd)
        return {"type": "file", "path": path, "size": before.st_size, "sha256": digest.hexdigest()}
    except OSError as error:
        raise models.DirectoryChecksumError("Cannot read {!r}: {}".format(path, error)) from error


def _open_subdirectory(fd, name, path, original, rules, ancestor_ids, forbidden, check):
    child = os.open(name, DIRECTORY_FLAGS, dir_fd=fd)
    try:
        found = models.identity(os.fstat(child))
        if found != models.identity(original):
            raise models.DirectoryChecksumError("Directory changed while opening: {!r}".format(path))
        if found in ancestor_ids:
            raise models.DirectoryChecksumError("Directory loop at {!r}".format(path))
        if found == forbidden:
            raise models.DirectoryChecksumError("Manifest directory is inside the scanned tree")
        child_frame = _frame(child, path, name, rules, check)
    except BaseException:
        os.close(child)
        raise
    return child_frame, found


def _walk(root_fd, rules, submit, check, forbidden):
    """Visit relative entries in component order without relying on recursion depth."""
    root_identity = models.identity(os.fstat(root_fd))
    stack = [_frame(root_fd, "", None, rules, check)]
    ancestors = {root_identity}
    try:
        while stack:
            check()
            top = stack[-1]
            next_name = next(top.remaining, None)
            if next_name is None:
                # A child must still have its expected name after workers finish its reads.
                yield None
                check()
                if _names(top.fd, top.path, rules, check) != top.names:
                    raise models.DirectoryChecksumError("Directory contents changed: {!r}".format(top.path))
                if top.name is not None:
                    value = os.stat(top.name, dir_fd=stack[-2].fd, follow_symlinks=False)
                    found = models.identity(os.fstat(top.fd))
                    if not stat.S_ISDIR(value.st_mode) or found != models.identity(value):
                        raise models.DirectoryChecksumError("Directory was replaced: {!r}".format(top.path))
                    ancestors.remove(found)
                stack.pop()
                if top.name is not None:
                    os.close(top.fd)
                continue
            name, native = next_name
            path = top.path + "/" + name if top.path else name
            try:
                value = os.stat(native, dir_fd=top.fd, follow_symlinks=False)
                is_directory = stat.S_ISDIR(value.st_mode)
                if rules.excludes(path, name, is_directory):
                    continue
                if value.st_dev != root_identity[0]:
                    raise models.DirectoryChecksumError("Unexpected filesystem boundary at {!r}".format(path))
                if is_directory:
                    child, found = _open_subdirectory(top.fd, native, path, value, rules, ancestors, forbidden, check)
                    stack.append(child)
                    ancestors.add(found)
                    yield {"type": "directory", "path": path}
                elif stat.S_ISREG(value.st_mode):
                    yield submit(top.fd, native, path, value)
                elif stat.S_ISLNK(value.st_mode):
                    target = manifest.portable_name(os.readlink(native, dir_fd=top.fd))
                    models.check_named(top.fd, native, models.fingerprint(value), path)
                    yield {"type": "symlink", "path": path, "target": target}
                else:
                    raise models.DirectoryChecksumError("Unsupported special file: {!r}".format(path))
            except OSError as error:
                raise models.DirectoryChecksumError("Cannot inspect {!r}: {}".format(path, error)) from error
    finally:
        for frame in reversed(stack[1:]):
            os.close(frame.fd)


def entries(root_fd, rules, jobs, cancel, forbidden, on_progress=None):
    """Yield sorted records with at most twice the worker count pending."""
    stop = threading.Event()
    pending = collections.deque()
    progress = _Progress(on_progress) if on_progress is not None else None

    def check():
        models.check_cancel(stop)
        models.check_cancel(cancel)

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:

        def submit(fd, name, path, value):
            job = _HashJob(fd)
            try:
                return pool.submit(job.run, name, path, value, check, progress)
            except RuntimeError as error:
                job.close()
                raise models.DirectoryChecksumError("Cannot start hashing {!r}: {}".format(path, error)) from error
            except BaseException:
                job.close()
                raise

        traversal = _walk(root_fd, rules, submit, check, forbidden)
        try:
            for value in traversal:
                if value is None:
                    while pending:
                        check()
                        yield _completed(pending.popleft(), check, progress)
                else:
                    pending.append(value)
                    if len(pending) >= 2 * jobs:
                        yield _completed(pending.popleft(), check, progress)
            if progress is not None:
                progress.report(final=True)
        finally:
            stop.set()
            traversal.close()


def _completed(value, check, progress):
    if progress is None:
        return value.result() if isinstance(value, concurrent.futures.Future) else value
    if isinstance(value, concurrent.futures.Future):
        while not value.done():
            check()
            progress.report()
            concurrent.futures.wait((value,), timeout=0.25)
        value = value.result()
    progress.report()
    return value
