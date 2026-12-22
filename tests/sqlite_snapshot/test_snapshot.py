"""SQLite snapshot behavior and publication regressions."""

import contextlib
import json
import os
import signal
import sqlite3
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path
from unittest import mock

import pytest

from la_dev_codex_plugins import sqlite_snapshot as snapshots
from la_dev_codex_plugins.sqlite_snapshot import _paths as paths
from la_dev_codex_plugins.sqlite_snapshot import _policy as policy
from la_dev_codex_plugins.sqlite_snapshot import _sqlite as native
from la_dev_codex_plugins.sqlite_snapshot import _worker as worker
from la_dev_codex_plugins.sqlite_snapshot import cli


@pytest.fixture
def database(tmp_path):
    source = tmp_path / "source ?#.sqlite"
    with contextlib.closing(sqlite3.connect(str(source))) as connection:
        connection.execute("CREATE TABLE entries(value)")
        connection.execute("INSERT INTO entries VALUES (42)")
        connection.commit()
    return source


def read_output(path):
    with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone() == ("delete",)
        return connection.execute("SELECT value FROM entries").fetchall()


def assert_no_stage(folder):
    assert not list(folder.glob(".la-dev-sqlite-snapshot-*"))


def test_committed_wal_and_standalone_read_only_output(database, tmp_path):
    result_path = tmp_path / "snapshot.sqlite"
    with contextlib.closing(sqlite3.connect(str(database))) as writer:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.execute("INSERT INTO entries VALUES (43)")
        writer.commit()
        wal = database.with_name(database.name + "-wal")
        before = wal.read_bytes()
        writer.execute("INSERT INTO entries VALUES (99)")

        result = snapshots.create_snapshot(database, result_path, check="full")

        assert wal.read_bytes() == before
        assert writer.execute("SELECT value FROM entries").fetchall() == [(42,), (43,), (99,)]
    assert result.path == result_path
    assert result.size == result_path.stat().st_size
    assert result.check == "full"
    assert result_path.stat().st_mode & 0o777 == 0o600
    assert read_output(result_path) == [(42,), (43,)]
    assert not list(tmp_path.glob("snapshot.sqlite-*"))
    assert_no_stage(tmp_path)


def test_existing_destination_or_sidecar_is_preserved(database, tmp_path):
    output = tmp_path / "output.sqlite"
    for other in (output, output.with_name(output.name + "-wal"), output.with_name(output.name + "-shm"), output.with_name(output.name + "-journal")):
        other.write_bytes(b"existing")
        with pytest.raises(snapshots.SnapshotError, match="already exists"):
            snapshots.create_snapshot(database, output)
        assert other.read_bytes() == b"existing"
        other.unlink()
    assert_no_stage(tmp_path)


def test_rejects_source_alias_and_invalid_files(database, tmp_path):
    alias = tmp_path / "alias.sqlite"
    alias.symlink_to(database)
    raw = tmp_path / "not-sqlite"
    raw.write_bytes(b"not database content")
    output = tmp_path / "output.sqlite"
    for source in (alias, raw, tmp_path / "missing"):
        with pytest.raises(snapshots.SnapshotError):
            snapshots.create_snapshot(source, output)
    with pytest.raises(snapshots.SnapshotError, match="separate"):
        snapshots.create_snapshot(database, database.with_name(database.name + "-journal"))
    assert not output.exists()
    assert_no_stage(tmp_path)


def test_parent_traversal_through_symlink_respects_dotdot(database, tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    (real / "child").mkdir()
    alias = tmp_path / "redirect"
    alias.symlink_to(real / "child", target_is_directory=True)
    created = snapshots.create_snapshot(database, alias / ".." / "output.sqlite")
    assert created.path == real / "output.sqlite"
    assert not (tmp_path / "output.sqlite").exists()


def test_staging_keeps_caller_owned_inode(database, tmp_path):
    directory = tmp_path / "private"
    directory.mkdir(mode=0o700)
    output = directory / "staging.sqlite"
    output.touch(mode=0o600)
    info = output.stat()
    identity = (info.st_dev, info.st_ino)
    with pytest.raises(snapshots.SnapshotError, match="same owned"):
        snapshots.capture_into_empty(database, output, expected_identity=(info.st_dev, info.st_ino + 1))
    assert output.stat().st_size == 0
    assert snapshots.capture_into_empty(database, output, expected_identity=identity).path == output
    assert output.stat().st_ino == info.st_ino
    assert read_output(output) == [(42,)]
    assert_no_stage(directory)


def test_source_replacement_refuses_publication(database, tmp_path, monkeypatch):
    moved = tmp_path / "moved.sqlite"
    output = tmp_path / "output.sqlite"
    capture = worker.run

    def replace(*args):
        result = capture(*args)
        database.rename(moved)
        database.write_bytes(moved.read_bytes())
        return result

    monkeypatch.setattr(worker, "run", replace)
    with pytest.raises(snapshots.SnapshotError, match="source was replaced"):
        snapshots.create_snapshot(database, output)
    assert not output.exists()
    assert_no_stage(tmp_path)


def test_competing_output_is_not_overwritten(database, tmp_path, monkeypatch):
    output = tmp_path / "output.sqlite"
    rename = paths.os.link

    def compete(*args, **kwargs):
        output.write_bytes(b"competing output")
        return rename(*args, **kwargs)

    monkeypatch.setattr(paths.os, "link", compete)
    with pytest.raises(snapshots.SnapshotError):
        snapshots.create_snapshot(database, output)
    assert output.read_bytes() == b"competing output"
    assert_no_stage(tmp_path)


def test_rejected_check_cannot_publish(database, tmp_path, monkeypatch):
    output = tmp_path / "output.sqlite"

    def reject(*_args):
        raise snapshots.SnapshotError("injected check failure")

    monkeypatch.setattr(worker, "run", reject)
    with pytest.raises(snapshots.SnapshotError, match="injected"):
        snapshots.create_snapshot(database, output)
    assert not output.exists()
    assert_no_stage(tmp_path)


def test_directory_sync_error_reports_existing_output(database, tmp_path, monkeypatch):
    output = tmp_path / "output.sqlite"
    sync = paths.os.fsync

    def fail_directory(fd):
        if output.exists():
            raise OSError("injected final sync failure")
        sync(fd)

    monkeypatch.setattr(paths.os, "fsync", fail_directory)
    with pytest.raises(snapshots.SnapshotPublishedError):
        snapshots.create_snapshot(database, output)
    assert read_output(output) == [(42,)]
    assert_no_stage(tmp_path)


@contextlib.contextmanager
def _exclusive_lock(source):
    # POSIX locks are process-wide. The Python and ctypes libraries may also be different builds.
    code = "import sqlite3,sys; db=sqlite3.connect(sys.argv[1]); db.execute('BEGIN EXCLUSIVE'); print('ready'); sys.stdin.readline(); db.close()"
    with subprocess.Popen([sys.executable, "-B", "-u", "-c", code, str(source)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True) as child:
        assert child.stdout is not None
        assert child.stdout.readline().strip() == "ready"

        def release():
            if child.poll() is None:
                child.communicate("\n", timeout=5)

        try:
            yield release
        finally:
            release()


def test_exclusive_lock_times_out_and_cleans_up(database, tmp_path):
    output = tmp_path / "output.sqlite"
    with _exclusive_lock(database), pytest.raises(snapshots.SnapshotTimeout):
        snapshots.create_snapshot(database, output, timeout=0.1)
    assert not output.exists()
    assert_no_stage(tmp_path)


def test_brief_lock_can_clear_within_the_deadline(database, tmp_path):
    output = tmp_path / "output.sqlite"
    with _exclusive_lock(database) as release:
        timer = threading.Timer(0.1, release)
        timer.start()
        try:
            assert snapshots.create_snapshot(database, output, timeout=3).path == output
        finally:
            timer.join()
    assert read_output(output) == [(42,)]


def test_cancellation_while_busy_preserves_absent_output(database, tmp_path):
    cancel = threading.Event()
    output = tmp_path / "output.sqlite"
    with _exclusive_lock(database):
        timer = threading.Timer(0.15, cancel.set)
        timer.start()
        try:
            with pytest.raises(snapshots.SnapshotCancelled):
                snapshots.create_snapshot(database, output, timeout=3, cancel=cancel)
        finally:
            timer.join()
    assert not output.exists()
    assert_no_stage(tmp_path)


def staging_request(database, output):
    output.touch(mode=0o600)
    return {
        "source": str(database),
        "source_identity": paths.identity(database.stat()),
        "staging": str(output),
        "staging_identity": paths.identity(output.stat()),
        "check": "quick",
        "limits": snapshots.SnapshotPolicy()._asdict(),
        "allow_missing_collation": None,
    }


def test_closed_native_staging_can_leave_a_shared_memory_sidecar(database, tmp_path, monkeypatch):
    output = tmp_path / "staging.sqlite"
    shm = output.with_name(output.name + "-shm")
    copy = native.copy
    verify = native.verify

    def copy_and_leave_shm(*args):
        copy(*args)
        shm.touch()

    def verify_and_leave_shm(*args):
        assert not shm.exists()
        verified = verify(*args)
        shm.touch()
        return verified

    monkeypatch.setattr(native, "copy", copy_and_leave_shm)
    monkeypatch.setattr(native, "verify", verify_and_leave_shm)
    assert worker._capture(staging_request(database, output), None)["status"] == "ok"
    assert not shm.exists()
    assert read_output(output) == [(42,)]


@pytest.mark.parametrize("suffix", ["-wal", "-journal", "-shm"])
def test_worker_preserves_unexpected_staging_sidecar(database, tmp_path, monkeypatch, suffix):
    output = tmp_path / "staging.sqlite"
    retained = output.with_name(output.name + suffix)
    copy = native.copy

    def copy_and_add_sidecar(*args):
        copy(*args)
        if suffix == "-shm":
            retained.symlink_to(database)
        else:
            retained.write_bytes(b"unexpected recovery data")

    monkeypatch.setattr(native, "copy", copy_and_add_sidecar)
    with pytest.raises(snapshots.SnapshotError, match="sidecar"):
        worker._capture(staging_request(database, output), None)
    if suffix == "-shm":
        assert retained.is_symlink()
        assert retained.resolve() == database
    else:
        assert retained.read_bytes() == b"unexpected recovery data"


def test_native_restart_keeps_an_external_commit_consistent(database, tmp_path, monkeypatch):
    output = tmp_path / "staging.sqlite"
    with contextlib.closing(sqlite3.connect(str(database))) as writer:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute("CREATE TABLE large(value)")
        writer.execute("INSERT INTO large VALUES (zeroblob(2097152))")
        writer.commit()
    library = native.load()
    step = library.sqlite3_backup_step
    changed = []

    def change_during_step(handle, pages):
        status = step(handle, pages)
        if status == 0 and not changed:
            mutation = "import sqlite3,sys; db=sqlite3.connect(sys.argv[1]); db.execute('UPDATE entries SET value=77'); db.execute('CREATE TABLE committed(value)'); db.execute('INSERT INTO committed VALUES (77)'); db.commit(); db.close()"
            subprocess.run([sys.executable, "-B", "-c", mutation, str(database)], check=True, timeout=5)
            changed.append(True)
        return status

    library.sqlite3_backup_step = change_during_step
    monkeypatch.setattr(native, "load", lambda: library)
    assert worker._capture(staging_request(database, output), None)["status"] == "ok"
    assert changed
    with contextlib.closing(sqlite3.connect(str(output))) as reader:
        assert reader.execute("SELECT value FROM committed").fetchall() == reader.execute("SELECT value FROM entries").fetchall() == [(77,)]


@pytest.mark.parametrize("check", ["quick", "full"])
def test_staging_accepts_only_the_named_missing_collation(database, tmp_path, check):
    with contextlib.closing(sqlite3.connect(str(database))) as db:
        db.create_collation("example_collation", lambda a, b: (a > b) - (a < b))
        db.execute("CREATE TABLE custom(value TEXT COLLATE example_collation)")
        db.execute("CREATE INDEX custom_order ON custom(value)")
        db.execute("INSERT INTO custom VALUES ('place')")
        db.commit()
    standalone = tmp_path / "standalone.sqlite"
    with pytest.raises(snapshots.SnapshotError, match="example_collation"):
        snapshots.create_snapshot(database, standalone, check=check)
    assert not standalone.exists()
    assert_no_stage(tmp_path)

    for allowed in ("another", "example", "example_collation_suffix", "EXAMPLE_COLLATION"):
        wrong = tmp_path / ("wrong-" + allowed + ".sqlite")
        wrong.touch(mode=0o600)
        with pytest.raises(snapshots.SnapshotError, match="example_collation"):
            snapshots.capture_into_empty(database, wrong, expected_identity=paths.identity(wrong.stat()), check=check, allow_missing_collation=allowed)

    accepted = tmp_path / "accepted.sqlite"
    accepted.touch(mode=0o600)
    result = snapshots.capture_into_empty(database, accepted, expected_identity=paths.identity(accepted.stat()), check=check, allow_missing_collation="example_collation")
    assert result.path == accepted
    assert result.size == accepted.stat().st_size
    assert result.check is None
    assert not list(tmp_path.glob("accepted.sqlite-*"))
    with contextlib.closing(sqlite3.connect(accepted.as_uri() + "?mode=ro", uri=True)) as reader:
        reader.create_collation("example_collation", lambda a, b: (a > b) - (a < b))
        assert reader.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert reader.execute("SELECT value FROM custom").fetchall() == [("place",)]


def test_collation_exception_preserves_success(database, tmp_path):
    accepted = tmp_path / "accepted.sqlite"
    accepted.touch(mode=0o600)
    result = snapshots.capture_into_empty(database, accepted, expected_identity=paths.identity(accepted.stat()), allow_missing_collation="example_collation")
    assert result.check == "quick"


@pytest.mark.parametrize("check", ["quick", "full"])
def test_collation_exception_rejects_an_integrity_error_row(database, tmp_path, check):
    pragma = "quick_check" if check == "quick" else "integrity_check"
    with contextlib.closing(sqlite3.connect(str(database))) as db:
        db.execute("CREATE TABLE duplicate(value)")
        db.execute("PRAGMA writable_schema=ON")
        db.execute("UPDATE sqlite_master SET rootpage=(SELECT rootpage FROM sqlite_master WHERE name='entries') WHERE name='duplicate'")
        db.commit()
    with contextlib.closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA main.journal_mode").fetchone() == ("delete",)
        row = db.execute("PRAGMA " + pragma + "(1)").fetchone()
        assert row
        assert row != ("ok",)

    bad = tmp_path / "bad.sqlite"
    bad.touch(mode=0o600)
    with pytest.raises(snapshots.SnapshotError, match=pragma):
        snapshots.capture_into_empty(database, bad, expected_identity=paths.identity(bad.stat()), check=check, allow_missing_collation="example_collation")


@pytest.mark.parametrize("verification", [{}, {"verified": False}, {"verified": 0}, {"verified": 1}, {"verified": None}, {"verified": "false"}])
def test_strict_snapshot_refuses_invalid_worker_confirmation(database, tmp_path, monkeypatch, verification):
    result = {"status": "ok", "size": 1, "fingerprint": [0] * 6 + [1, 0, 0]}
    result.update(verification)
    process = mock.MagicMock()
    process.__enter__.return_value = process
    process.communicate.return_value = (json.dumps(result).encode("ascii"), None)
    process.returncode = 0
    monkeypatch.setattr(worker.subprocess, "Popen", mock.Mock(return_value=process))

    output = tmp_path / "strict.sqlite"
    with pytest.raises(snapshots.SnapshotError) as failure:
        snapshots.create_snapshot(database, output)
    assert isinstance(failure.value.__cause__, (KeyError, ValueError))
    assert not output.exists()
    assert_no_stage(tmp_path)


def test_caller_sqlite_exclusive_lock_survives_snapshot_attempt(database, tmp_path):
    output = tmp_path / "output.sqlite"
    code = "import sqlite3,sys; db=sqlite3.connect(sys.argv[1],timeout=0); db.execute('BEGIN EXCLUSIVE')"
    with contextlib.closing(sqlite3.connect(str(database))) as caller:
        caller.execute("BEGIN EXCLUSIVE")
        with pytest.raises(snapshots.SnapshotTimeout, match="time limit"):
            snapshots.create_snapshot(database, output, timeout=0.15)
        result = subprocess.run([sys.executable, "-B", "-c", code, str(database)], check=False, capture_output=True, timeout=5)
        assert result.returncode
        assert b"database is locked" in result.stderr
        assert caller.in_transaction
    assert not output.exists()
    assert_no_stage(tmp_path)


def test_hardlinked_source_is_refused(database, tmp_path):
    alias = tmp_path / "alternate.sqlite"
    os.link(database, alias)
    with pytest.raises(snapshots.SnapshotError, match="singly linked"):
        snapshots.create_snapshot(alias, tmp_path / "output.sqlite")


def test_hardlinked_wal_index_is_refused_before_capture(database, tmp_path, monkeypatch):
    index = database.with_name(database.name + "-shm")
    index.write_bytes(b"synthetic WAL index")
    alternate = tmp_path / "alternate"
    os.link(index, alternate)
    output = tmp_path / "output.sqlite"

    def unexpected(*_args):
        pytest.fail("A multiply linked WAL index must be refused before native capture")

    monkeypatch.setattr(worker, "run", unexpected)
    with pytest.raises(snapshots.SnapshotError):
        snapshots.create_snapshot(database, output)
    assert alternate.read_bytes() == b"synthetic WAL index"
    assert not output.exists()
    assert_no_stage(tmp_path)


def test_cli_interrupt_preserves_cleanup_diagnostic(database, tmp_path, monkeypatch, capsys):
    output = tmp_path / "output.sqlite"
    remove_stage = paths._remove_stage

    def interrupt(*_args):
        raise KeyboardInterrupt

    def cleanup(*args):
        remove_stage(*args)
        raise OSError("injected cleanup failure")

    monkeypatch.setattr(worker, "run", interrupt)
    monkeypatch.setattr(paths, "_remove_stage", cleanup)
    assert cli.main([str(database), str(output)]) == 130
    assert "injected cleanup failure" in capsys.readouterr().err
    assert not output.exists()
    assert_no_stage(tmp_path)


@pytest.mark.parametrize("during", ["cleanup", "sync"])
def test_cli_interrupt_after_publication_keeps_readable_snapshot(database, tmp_path, monkeypatch, capsys, during):
    output = tmp_path / "output.sqlite"
    remove_stage = paths._remove_stage
    real_sync = paths.os.fsync

    def cleanup(*args):
        remove_stage(*args)
        if during == "cleanup":
            raise KeyboardInterrupt

    def sync(fd):
        if during == "sync" and stat.S_ISDIR(os.fstat(fd).st_mode):
            raise KeyboardInterrupt
        real_sync(fd)

    monkeypatch.setattr(paths, "_remove_stage", cleanup)
    monkeypatch.setattr(paths.os, "fsync", sync)
    assert cli.main([str(database), str(output)]) == 130
    assert str(output.resolve()) in capsys.readouterr().err
    assert read_output(output) == [(42,)]
    assert_no_stage(tmp_path)


def test_setgid_output_parent_is_supported(database, tmp_path):
    parent = tmp_path / "shared"
    parent.mkdir()
    parent.chmod(0o2700)
    if not parent.stat().st_mode & 0o2000:
        pytest.skip("Filesystem does not honor setgid directories")
    assert snapshots.create_snapshot(database, parent / "output.sqlite").path.is_file()
    assert_no_stage(parent)


def test_strict_busy_retry_is_shared_policy():
    class Library:
        def __init__(self):
            self.codes = iter((5, 0, 6, 101))
            self.attempted = []

        def sqlite3_backup_step(self, _backup, _pages):
            value = next(self.codes)
            self.attempted.append(value)
            return value

        def sqlite3_backup_remaining(self, _backup):
            return 500

    library = Library()
    budget = policy.Budget(snapshots.SnapshotPolicy(timeout=120, retry_delay=0, busy_retries=1, nonprogress_retries=1), "quick", None)
    with pytest.raises(snapshots.SnapshotBusy):
        native._copy_pages(library, None, budget)
    assert library.attempted == [5, 0, 6]


def test_cli_cancellation_handler_and_exit_status(database, tmp_path, monkeypatch, capsys):
    before = {number: signal.getsignal(number) for number in (signal.SIGINT, signal.SIGTERM)}
    output = tmp_path / "output.sqlite"
    assert cli.main([str(database), str(output)]) == 0
    assert str(output) in capsys.readouterr().out
    assert {number: signal.getsignal(number) for number in before} == before

    def cancel(*_args, **kwargs):
        handler = signal.getsignal(signal.SIGINT)
        assert callable(handler)
        handler(signal.SIGINT, None)
        assert kwargs["cancel"].is_set()
        raise snapshots.SnapshotCancelled("injected")

    monkeypatch.setattr(cli.core, "create_snapshot", cancel)
    assert cli.main([str(database), str(output)]) == 130
    assert {number: signal.getsignal(number) for number in before} == before


@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM])
def test_cli_signal_while_busy_preserves_absent_output(database, tmp_path, number):
    output = tmp_path / "output.sqlite"
    code = "import sys; sys.path.insert(0, sys.argv.pop(1)); from la_dev_codex_plugins.sqlite_snapshot.cli import main; raise SystemExit(main())"
    package_parent = Path(cli.__file__).resolve().parents[2]
    command = [sys.executable, "-B", "-c", code, str(package_parent), "--timeout", "15", str(database), str(output)]
    with _exclusive_lock(database), subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        try:
            deadline = time.monotonic() + 5
            while not list(tmp_path.glob(".la-dev-sqlite-snapshot-*")):
                if child.poll() is not None:
                    pytest.fail("Snapshot CLI exited before capture: {!r}".format(child.communicate()[1]))
                assert time.monotonic() < deadline
                time.sleep(0.01)
            child.send_signal(number)
            _, stderr = child.communicate(timeout=5)
        finally:
            if child.poll() is None:
                child.kill()
                child.communicate(timeout=5)
        assert child.returncode == 130, stderr
    assert not output.exists()
    assert_no_stage(tmp_path)
