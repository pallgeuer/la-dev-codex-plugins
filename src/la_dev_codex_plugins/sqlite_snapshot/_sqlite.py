"""Native SQLite Online Backup and staged database checks."""

import contextlib
import ctypes
import ctypes.util
import os
import sys

from . import _policy as policy

_OK = 0
_ERROR = 1
_BUSY = 5
_LOCKED = 6
_ROW = 100
_DONE = 101
_READONLY = 1
_READWRITE = 2
_NOFOLLOW = 0x01000000
_MISSING_COLLATION = b"no such collation sequence: "
_PTR = ctypes.c_void_p
_PROGRESS = ctypes.CFUNCTYPE(ctypes.c_int, _PTR)
_SIGNATURES = (
    ("libversion_number", (), ctypes.c_int),
    ("open_v2", (ctypes.c_char_p, ctypes.POINTER(_PTR), ctypes.c_int, ctypes.c_char_p), ctypes.c_int),
    ("close", (_PTR,), ctypes.c_int),
    ("errcode", (_PTR,), ctypes.c_int),
    ("errmsg", (_PTR,), ctypes.c_char_p),
    ("db_readonly", (_PTR, ctypes.c_char_p), ctypes.c_int),
    ("busy_timeout", (_PTR, ctypes.c_int), ctypes.c_int),
    ("backup_init", (_PTR, ctypes.c_char_p, _PTR, ctypes.c_char_p), _PTR),
    ("backup_step", (_PTR, ctypes.c_int), ctypes.c_int),
    ("backup_remaining", (_PTR,), ctypes.c_int),
    ("backup_finish", (_PTR,), ctypes.c_int),
    ("progress_handler", (_PTR, ctypes.c_int, _PROGRESS, _PTR), None),
    ("prepare_v2", (_PTR, ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(_PTR), ctypes.POINTER(ctypes.c_char_p)), ctypes.c_int),
    ("step", (_PTR,), ctypes.c_int),
    ("column_text", (_PTR, ctypes.c_int), ctypes.c_char_p),
    ("finalize", (_PTR,), ctypes.c_int),
)


def load():
    """Load a native SQLite library with the required backup and validation API."""
    try:
        name = ctypes.util.find_library("sqlite3")
        if not name:
            name = "/usr/lib/libsqlite3.dylib" if sys.platform == "darwin" else "libsqlite3.so.0"
        lib = ctypes.CDLL(name)
        for symbol, args, result in _SIGNATURES:
            function = getattr(lib, "sqlite3_" + symbol)
            function.argtypes = args
            function.restype = result
    except (OSError, AttributeError) as error:
        raise policy.SnapshotError("A native SQLite library with the Online Backup API is required: {}".format(error)) from error
    if lib.sqlite3_libversion_number() < 3022000:
        raise policy.SnapshotError("SQLite 3.22 or newer is required for read-only WAL sources")
    return lib


def _retryable(code):
    return code & 0xFF in (_BUSY, _LOCKED)


def _require(code, action, budget):
    if code != _OK:
        budget.check()
        if _retryable(code):
            raise policy.SnapshotBusy("{} (SQLite code {})".format(action, code))
        raise policy.SnapshotError("{} (SQLite code {})".format(action, code))


@contextlib.contextmanager
def _connection(lib, name, flags, budget):
    handle = _PTR()
    budget.check()
    failed = True
    try:
        if lib.sqlite3_libversion_number() >= 3031000:
            flags |= _NOFOLLOW
        code = lib.sqlite3_open_v2(os.fsencode(name), ctypes.byref(handle), flags, None)
        _require(code, "Cannot open SQLite database", budget)
        _require(lib.sqlite3_busy_timeout(handle, 0), "Cannot configure SQLite busy handling", budget)
        if flags & _READONLY and lib.sqlite3_db_readonly(handle, b"main") != 1:
            raise policy.SnapshotError("SQLite source did not open read-only")

        @_PROGRESS
        def progress(_data):
            return int(budget.cancelled() or budget.expired())

        lib.sqlite3_progress_handler(handle, 1000, progress, None)
        yield handle
        failed = False
    finally:
        if handle:
            code = lib.sqlite3_close(handle)
            if code != _OK and not failed:
                _require(code, "Cannot close SQLite database", budget)


class _MissingCollation(policy.SnapshotError):
    """SQLite could not prepare a pragma because a collation was unavailable."""

    def __init__(self, message):
        super().__init__("Cannot prepare SQLite snapshot validation: " + message.decode("utf-8", "replace"))
        self.name = message[len(_MISSING_COLLATION) :]


def _expect_row(lib, connection, query, expected, budget):
    """Run a fixed pragma and accept only one exact success row."""
    statement = _PTR()
    budget.check()
    failed = True
    try:
        code = lib.sqlite3_prepare_v2(connection, query, -1, ctypes.byref(statement), None)
        if code == _ERROR and not statement:
            message = lib.sqlite3_errmsg(connection)
            if message and message.startswith(_MISSING_COLLATION):
                budget.check()
                raise _MissingCollation(message)
        _require(code, "Cannot prepare SQLite snapshot validation", budget)
        code = lib.sqlite3_step(statement)
        if code != _ROW:
            if code == _DONE:
                raise policy.SnapshotError("SQLite snapshot validation returned no result")
            _require(code, "SQLite snapshot validation failed", budget)
        if lib.sqlite3_column_text(statement, 0) != expected:
            raise policy.SnapshotError("Staged database failed {}".format(query.decode("ascii")))
        code = lib.sqlite3_step(statement)
        if code != _DONE:
            if code == _ROW:
                raise policy.SnapshotError("SQLite snapshot validation returned an unexpected additional row")
            _require(code, "SQLite snapshot validation could not finish", budget)
        failed = False
    finally:
        if statement:
            code = lib.sqlite3_finalize(statement)
            if code != _OK and not failed:
                _require(code, "Cannot finalize SQLite snapshot validation", budget)


def _copy_pages(lib, backup, budget, busy=0):
    nonprogress = 0
    remaining = None
    while True:
        budget.check()
        code = lib.sqlite3_backup_step(backup, 256)
        if code == _DONE:
            return
        if _retryable(code):
            busy += 1
            if budget.policy.busy_retries is not None and busy > budget.policy.busy_retries:
                raise policy.SnapshotBusy("Database remained locked after the allowed retries")
            budget.retry()
            continue
        _require(code, "SQLite Online Backup failed", budget)
        if budget.policy.nonprogress_retries is not None:
            current = lib.sqlite3_backup_remaining(backup)
            if remaining is not None and current >= remaining:
                nonprogress += 1
                if nonprogress > budget.policy.nonprogress_retries:
                    raise policy.SnapshotBusy("Database changed repeatedly during capture")
            remaining = current


def copy(lib, source, destination, budget):
    """Copy committed data and leave a closed rollback-journal destination."""
    with _connection(lib, source, _READONLY, budget) as reader, _connection(lib, destination, _READWRITE, budget) as writer:
        busy = 0
        while True:
            budget.check()
            backup = lib.sqlite3_backup_init(writer, b"main", reader, b"main")
            if backup:
                break
            code = lib.sqlite3_errcode(writer)
            if _retryable(code) and budget.policy.retry_initialization:
                busy += 1
                if budget.policy.busy_retries is None or busy <= budget.policy.busy_retries:
                    budget.retry()
                    continue
            if code == _OK:
                raise policy.SnapshotError("SQLite Online Backup did not return a handle")
            _require(code, "Cannot start SQLite Online Backup", budget)
        failed = True
        try:
            _copy_pages(lib, backup, budget, busy)
            failed = False
        finally:
            code = lib.sqlite3_backup_finish(backup)
            if not failed:
                _require(code, "Cannot finish SQLite Online Backup", budget)
        _expect_row(lib, writer, b"PRAGMA journal_mode=DELETE", b"delete", budget)


def verify(lib, destination, check, budget):
    """Check a standalone reopen and report whether data validation could run."""
    statement = b"PRAGMA quick_check(1)" if check == "quick" else b"PRAGMA integrity_check(1)"
    verified = True
    with _connection(lib, destination, _READONLY, budget) as reader:
        _expect_row(lib, reader, b"PRAGMA main.journal_mode", b"delete", budget)
        try:
            _expect_row(lib, reader, statement, b"ok", budget)
        except _MissingCollation as error:
            allowed = budget.allow_missing_collation
            if allowed is None or error.name != allowed.encode("ascii"):
                raise
            verified = False
    budget.check()
    return verified
