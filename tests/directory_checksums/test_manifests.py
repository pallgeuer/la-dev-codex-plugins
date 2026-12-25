"""Public directory-manifest behavior and filesystem regressions."""

import contextlib
import errno
import gzip
import hashlib
import io
import json
import os
import pathlib
import select
import signal
import stat
import subprocess
import sys
import tempfile
import threading

import pytest

from la_dev_codex_plugins import directory_checksums as checksums
from la_dev_codex_plugins.directory_checksums import _files as files
from la_dev_codex_plugins.directory_checksums import _manifest as codec
from la_dev_codex_plugins.directory_checksums import _scan as scan
from la_dev_codex_plugins.directory_checksums import cli


@pytest.fixture
def tree(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    return root


def rows(manifest):
    return [json.loads(line) for line in gzip.decompress(manifest.read_bytes()).splitlines()]


def test_streaming_manifest_matches_path_manifest_and_reports_progress(tree, tmp_path):
    (tree / "one").write_bytes(b"abc")
    (tree / "two").write_bytes(b"defg")
    (tree / "link").symlink_to("one")
    skipped = tree / "skip"
    skipped.mkdir()
    (skipped / "ignored").write_bytes(b"does not count")
    path = tmp_path / "manifest.gz"
    expected = checksums.create_manifest(tree, path, exclude_dir_names=["skip"], jobs=2)
    observed = io.BytesIO()
    caller = threading.get_ident()
    updates = []

    def report(observation):
        assert threading.get_ident() == caller
        updates.append(observation)

    assert checksums.stream_manifest(tree, observed, exclude_dir_names=["skip"], jobs=2, on_progress=report) == expected
    assert observed.getvalue() == path.read_bytes()
    assert updates[-1].bytes_read == 7
    assert updates[-1].files == 2
    assert updates[-1].path in ("one", "two")
    assert not observed.closed
    captured = []
    with path.open("rb") as stream:
        info = checksums.inspect_manifest_stream(stream, on_entry=captured.append)
        assert not stream.closed
    assert info.exclude_dir_names == ("skip",)
    assert info.summary == expected
    converted = io.BytesIO()
    assert checksums.write_manifest_entries(converted, iter(captured), exclude_dir_names=["skip"]) == expected
    assert converted.getvalue() == observed.getvalue()
    converted.seek(0)
    observed.seek(0)
    assert checksums.compare_manifest_streams(converted, observed).matches


def test_streaming_sink_must_not_be_an_open_regular_file(tree):
    observed = tree / "baseline.gz"
    observed.write_bytes(b"keep")
    with observed.open("rb+") as output, pytest.raises(checksums.DirectoryChecksumError, match="regular file"):
        checksums.stream_manifest(tree, output)
    assert observed.read_bytes() == b"keep"


def test_stream_reader_detects_incomplete_footers_and_mismatched_rules():
    kept = io.BytesIO()
    checksums.write_manifest_entries(kept, [], exclude_dir_names=["kept"])
    other = io.BytesIO()
    checksums.write_manifest_entries(other, [], exclude_dir_names=["other"])
    with pytest.raises(checksums.DirectoryChecksumError, match="different exclusion"):
        checksums.compare_manifest_streams(io.BytesIO(kept.getvalue()), io.BytesIO(other.getvalue()))
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.compare_manifest_streams(io.BytesIO(kept.getvalue()), io.BytesIO(kept.getvalue()[:-7]))
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.inspect_manifest_stream(io.BytesIO(kept.getvalue()[:-7]))


def test_stream_accepts_a_non_seekable_pipe(tree):
    (tree / "file").write_bytes(b"fixture")
    source, sink = os.pipe()
    with os.fdopen(sink, "wb") as output:
        checksums.stream_manifest(tree, output)
    with os.fdopen(source, "rb") as incoming:
        info = checksums.inspect_manifest_stream(incoming)
    assert info.summary == checksums.ManifestSummary(1, 0, 0, 7)


@pytest.mark.parametrize("scan_tree", [True, False])
def test_stream_short_writes_are_completed_and_flushed(scan_tree, tree):
    class ShortOutput(io.BytesIO):
        flushed = False

        def write(self, data):
            return super().write(memoryview(data)[:1])

        def flush(self):
            self.flushed = True

    output = ShortOutput()
    results = checksums.stream_manifest(tree, output) if scan_tree else checksums.write_manifest_entries(output, [])
    assert output.flushed
    assert not output.closed
    assert checksums.inspect_manifest_stream(io.BytesIO(output.getvalue())).summary == results


@pytest.mark.parametrize("scan_tree", [True, False])
def test_stream_output_without_progress_fails(scan_tree, tree):
    class BlockedOutput:
        def write(self, _data):
            return None

    operation = checksums.stream_manifest if scan_tree else checksums.write_manifest_entries
    args = (tree, BlockedOutput()) if scan_tree else (BlockedOutput(), [])
    with pytest.raises(checksums.DirectoryChecksumError):
        operation(*args)


def test_stream_readers_accept_a_fragmented_gzip_header():
    class FragmentedInput(io.BytesIO):
        def read(self, size=-1):
            return super().read(min(1, size) if size >= 0 else size)

    payload = io.BytesIO()
    summary = checksums.write_manifest_entries(payload, [{"type": "directory", "path": "a"}])
    data = payload.getvalue()
    event = threading.Event()
    incoming = FragmentedInput(data)
    assert checksums.inspect_manifest_stream(incoming).summary == summary
    assert not incoming.closed
    assert checksums.compare_manifest_streams(FragmentedInput(data), FragmentedInput(data), cancel=event).matches


def test_stream_cancellation_before_pulling_entries_and_after_the_trailer():
    event = threading.Event()
    reference = io.BytesIO()
    checksums.write_manifest_entries(reference, [])

    class CancellingOutput(io.BytesIO):
        def __init__(self, limit):
            super().__init__()
            self.limit = limit

        def write(self, data):
            assert not event.is_set()
            count = super().write(data)
            if self.tell() >= self.limit:
                event.set()
            return count

    def unexpected_entries():
        pytest.fail("A cancelled operation tried to consume caller entries")
        yield

    with pytest.raises(checksums.ChecksumCancelled):
        checksums.write_manifest_entries(CancellingOutput(1), unexpected_entries(), cancel=event)
    event.clear()
    with pytest.raises(checksums.ChecksumCancelled):
        checksums.write_manifest_entries(CancellingOutput(len(reference.getvalue())), [], cancel=event)


def test_stream_rejects_spooled_output_without_requesting_a_descriptor(tree):
    class Spool(tempfile.SpooledTemporaryFile):
        def fileno(self):
            pytest.fail("Inspecting the spool's descriptor would move its bytes to disk")

    with Spool() as output, pytest.raises(checksums.DirectoryChecksumError):
        checksums.stream_manifest(tree, output)


def test_stream_entries_use_canonical_exclusions_and_reject_non_objects():
    output = io.BytesIO()
    checksums.write_manifest_entries(output, [], exclude_paths=["a.b", "a/b"], exclude_dir_names=["caf\udcc3\udca9"])
    info = checksums.inspect_manifest_stream(io.BytesIO(output.getvalue()))
    assert info.exclude_paths == ("a/b", "a.b")
    assert info.exclude_dir_names == ("caf\u00e9",)
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.write_manifest_entries(io.BytesIO(), [None])


def test_stream_progress_counts_completed_hashes_before_ordered_emission(tree, monkeypatch):
    (tree / "a").write_bytes(b"a")
    (tree / "b").write_bytes(b"bbbb")
    release = threading.Event()
    hash_file = scan._hash_file
    updates = []

    def gated(fd, name, *args):
        if name == "a":
            assert release.wait(5)
        return hash_file(fd, name, *args)

    def report(observation):
        updates.append(observation)
        if observation.files:
            release.set()

    monkeypatch.setattr(scan, "_hash_file", gated)
    checksums.stream_manifest(tree, io.BytesIO(), jobs=2, on_progress=report)
    assert any(value.bytes_read == 4 and value.files == 1 for value in updates)
    assert updates[-1].files == 2


def test_stream_scan_does_not_finish_after_root_is_replaced(tree):
    output = io.BytesIO()

    def move_root(_observation):
        tree.rename(tree.with_name("moved"))
        tree.mkdir()

    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.stream_manifest(tree, output, on_progress=move_root)
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.inspect_manifest_stream(io.BytesIO(output.getvalue()))


def write_rows(manifest, entries):
    manifest.write_bytes(gzip.compress("".join(json.dumps(row) + "\n" for row in entries).encode("ascii")))


def test_deterministic_records_and_literal_metadata(tree, tmp_path):
    (tree / "a").mkdir()
    (tree / "a" / "empty").mkdir()
    (tree / "a" / "z").write_bytes(b"abc")
    (tree / "a-").symlink_to("/nonexistent")
    (tree / "literal\nname").symlink_to("a/z")
    os.link(tree / "a" / "z", tree / "same-file")
    first = tmp_path / "first.gz"
    second = tmp_path / "second.gz"

    assert checksums.create_manifest(tree, first) == checksums.ManifestSummary(2, 2, 2, 6)
    assert checksums.create_manifest(tree, second, jobs=3) == checksums.ManifestSummary(2, 2, 2, 6)
    assert first.read_bytes() == second.read_bytes()
    assert first.stat().st_mode & 0o777 == 0o600
    entries = rows(first)[1:-1]
    assert [row["path"] for row in entries] == ["a", "a/empty", "a/z", "a-", "literal\nname", "same-file"]
    assert entries[2]["sha256"] == hashlib.sha256(b"abc").hexdigest()
    assert entries[3]["target"] == "/nonexistent"
    assert checksums.verify_manifest(tree, first, jobs=2).matches


@pytest.mark.skipif(os.name != "posix", reason="POSIX byte filename")
def test_posix_byte_filename_and_target(tree, tmp_path):
    name = os.fsencode(tree) + b"/bad-\xff"
    try:
        pathlib.Path(os.fsdecode(name)).symlink_to(os.fsdecode(b"absent-\xfe"))
    except OSError as error:
        pytest.skip("filesystem does not allow this byte name: {}".format(error))
    manifest = tmp_path / "baseline.gz"
    checksums.create_manifest(tree, manifest)
    entry = rows(manifest)[1]
    assert entry["path"] == os.fsdecode(b"bad-\xff")
    assert entry["target"] == os.fsdecode(b"absent-\xfe")
    assert checksums.verify_manifest(tree, manifest).matches


def test_verify_and_offline_compare_classifications(tree, tmp_path):
    (tree / "same-size").write_bytes(b"old")
    (tree / "gone").mkdir()
    (tree / "type").mkdir()
    first, second = tmp_path / "old.gz", tmp_path / "new.gz"
    checksums.create_manifest(tree, first)
    before = (tree / "same-size").stat()
    (tree / "same-size").write_bytes(b"new")
    os.utime(tree / "same-size", ns=(before.st_atime_ns, before.st_mtime_ns))
    (tree / "gone").rmdir()
    (tree / "type").rmdir()
    (tree / "type").symlink_to("gone")
    (tree / "added").touch()

    findings = []
    compared = checksums.verify_manifest(tree, first, on_difference=findings.append)
    assert compared == checksums.ComparisonResult(1, 1, 2)
    assert [(item.kind, item.path) for item in findings] == [("added", "added"), ("missing", "gone"), ("changed", "same-size"), ("changed", "type")]
    assert findings[-1].expected["type"] == "directory"
    assert findings[-1].observed["type"] == "symlink"

    checksums.create_manifest(tree, second)
    tree.rename(tmp_path / "moved")
    saved_findings = []
    assert checksums.compare_manifests(first, second, on_difference=saved_findings.append) == compared
    assert saved_findings == findings


def test_exclusions_are_exact_and_saved(tree, tmp_path):
    for name in ("ignore", "sub", ".git"):
        (tree / name).mkdir()
    (tree / "sub" / ".git").touch()
    (tree / "ignored").touch()
    (tree / "sub" / "ignore").touch()
    old, new = tmp_path / "old.gz", tmp_path / "new.gz"
    checksums.create_manifest(tree, old, exclude_paths=["ignore"], exclude_dir_names=[".git"])
    assert [row["path"] for row in rows(old)[1:-1]] == ["ignored", "sub", "sub/.git", "sub/ignore"]
    (tree / "ignore" / "changes").touch()
    assert checksums.verify_manifest(tree, old).matches
    checksums.create_manifest(tree, new, exclude_dir_names=[".git"])
    with pytest.raises(checksums.DirectoryChecksumError, match="exclusion"):
        checksums.compare_manifests(old, new)


def test_exclusion_byte_escapes_are_normalized_only_at_the_api_boundary(tree, tmp_path):
    (tree / "file-\u00e9").touch()
    (tree / "dir-\u00e9").mkdir()
    (tree / "keep").touch()
    names = {entry.name.split("-")[0]: os.fsencode(entry.name) for entry in tree.iterdir()}
    baseline, escaped = tmp_path / "baseline.gz", tmp_path / "escaped.gz"
    for destination, encoding in ((baseline, "utf-8"), (escaped, "ascii")):
        checksums.create_manifest(
            tree,
            destination,
            exclude_paths=[names["file"].decode(encoding, "surrogateescape")],
            exclude_dir_names=[names["dir"].decode(encoding, "surrogateescape")],
        )
    assert baseline.read_bytes() == escaped.read_bytes()
    entries = rows(escaped)
    assert [row["path"] for row in entries[1:-1]] == ["keep"]
    assert checksums.verify_manifest(tree, escaped).matches

    locale_manifest = tmp_path / "locale.gz"
    code = """
import os
import sys
import tempfile
from la_dev_codex_plugins import directory_checksums as checksums

source, destination = sys.argv[1:]
names = {name.split("-")[0]: name for name in os.listdir(source)}
checksums.create_manifest(source, destination, exclude_paths=[names["file"]], exclude_dir_names=[names["dir"]])
"""
    environment = dict(os.environ, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0", PYTHONPATH=str(pathlib.Path(checksums.__file__).resolve().parents[2]))
    subprocess.run([sys.executable, "-B", "-c", code, str(tree), str(locale_manifest)], env=environment, check=True)
    assert baseline.read_bytes() == locale_manifest.read_bytes()

    entries[0]["exclude_paths"] = [names["file"].decode("ascii", "surrogateescape")]
    write_rows(escaped, entries)
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.verify_manifest(tree, escaped)


@pytest.mark.parametrize("exclude", ["/absolute", "a/../b", ".", "", "a//b"])
def test_nonrelative_exclusion_is_refused(tree, tmp_path, exclude):
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.create_manifest(tree, tmp_path / "baseline.gz", exclude_paths=[exclude])


@pytest.mark.parametrize("case", ["unsafe-path", "duplicate", "unordered", "missing-parent", "boolean-size", "boolean-total", "bad-digest", "trailing-data", "truncated", "crc"])
def test_bad_baseline_is_rejected_before_hashing(tree, tmp_path, monkeypatch, case):
    (tree / "a").touch()
    (tree / "b").touch()
    manifest = tmp_path / "baseline.gz"
    checksums.create_manifest(tree, manifest)
    entries = rows(manifest)
    if case == "unsafe-path":
        entries[1]["path"] = "../a"
    if case == "duplicate":
        entries[2] = entries[1]
    if case == "unordered":
        entries[1], entries[2] = entries[2], entries[1]
    if case == "missing-parent":
        entries[1]["path"] = "a/b"
    if case == "boolean-size":
        entries[1]["size"] = False
    if case == "boolean-total":
        entries[-1]["counts"]["bytes"] = False
    if case == "bad-digest":
        entries[1]["sha256"] = ""
    if case == "trailing-data":
        entries.append(entries[0])
    write_rows(manifest, entries)
    if case == "truncated":
        manifest.write_bytes(manifest.read_bytes()[:-3])
    if case == "crc":
        contents = bytearray(manifest.read_bytes())
        contents[-8] ^= 1
        manifest.write_bytes(contents)

    def unexpected(*_args):
        pytest.fail("A bad baseline must be rejected before the first live scan")

    monkeypatch.setattr(scan, "entries", unexpected)
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.verify_manifest(tree, manifest)
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.compare_manifests(manifest, manifest)


def test_duplicate_json_keys_and_oversized_record_are_rejected(tree, tmp_path):
    manifest = tmp_path / "baseline.gz"
    checksums.create_manifest(tree, manifest)
    text = gzip.decompress(manifest.read_bytes())
    for bad_text in (
        text.replace(b'"schema":1', b'"schema":0,"schema":1'),
        text.replace(b"\n", b" " * (1024 * 1024) + b"\n", 1),
    ):
        manifest.write_bytes(gzip.compress(bad_text))
        with pytest.raises(checksums.DirectoryChecksumError):
            checksums.compare_manifests(manifest, manifest)


def test_refuse_internal_output_and_final_symlinks(tree, tmp_path):
    alias = tmp_path / "alias"
    alias.symlink_to(tree, target_is_directory=True)
    with pytest.raises(checksums.DirectoryChecksumError, match="outside"):
        checksums.create_manifest(tree, alias / "baseline.gz")
    with pytest.raises(checksums.DirectoryChecksumError, match="outside"):
        checksums.create_manifest(alias, tree / "baseline.gz")
    target = tmp_path / "target.gz"
    target.write_bytes(b"saved")
    path = tmp_path / "baseline.gz"
    path.symlink_to(target)
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.create_manifest(tree, path, replace=True)
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.verify_manifest(tree, path)
    assert target.read_bytes() == b"saved"


def test_output_resolution_respects_symlink_then_parent(tree, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "child").mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(outside / "child", target_is_directory=True)
    checksums.create_manifest(tree, str(alias / ".." / "record.gz"))
    assert (outside / "record.gz").is_file()
    assert not (tmp_path / "record.gz").exists()


def test_explicit_replacement_and_no_hidden_temporary(tree, tmp_path):
    manifest = tmp_path / "baseline.gz"
    checksums.create_manifest(tree, manifest)
    original = manifest.read_bytes()
    (tree / "added").touch()
    with pytest.raises(checksums.DirectoryChecksumError, match="already exists"):
        checksums.create_manifest(tree, manifest)
    assert manifest.read_bytes() == original
    alias = tmp_path / "alias.gz"
    os.link(manifest, alias)
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.create_manifest(tree, manifest, replace=True)
    alias.unlink()
    assert checksums.create_manifest(tree, manifest, replace=True).files == 1
    assert checksums.verify_manifest(tree, manifest).matches
    assert not list(tmp_path.glob(".*.pending"))


@pytest.mark.parametrize("replace", [False, True])
def test_intervening_destination_change_is_preserved(tree, tmp_path, monkeypatch, replace):
    manifest = tmp_path / "baseline.gz"
    if replace:
        checksums.create_manifest(tree, manifest)
    original_sync = files.os.fsync

    def fsync(fd):
        original_sync(fd)
        if pathlib.Path(tmp_path).joinpath("raced").exists():
            return
        (tmp_path / "raced").touch()
        other = tmp_path / "other.gz"
        other.write_bytes(b"intervening file")
        other.replace(manifest)

    monkeypatch.setattr(files.os, "fsync", fsync)
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.create_manifest(tree, manifest, replace=replace)
    assert manifest.read_bytes() == b"intervening file"
    assert not list(tmp_path.glob(".*.pending"))


def test_late_cancellation_preserves_baseline(tree, tmp_path, monkeypatch):
    manifest = tmp_path / "baseline.gz"
    checksums.create_manifest(tree, manifest)
    before = manifest.read_bytes()
    (tree / "new").touch()
    cancel = threading.Event()
    real_sync = files.os.fsync

    def fsync(fd):
        real_sync(fd)
        cancel.set()

    monkeypatch.setattr(files.os, "fsync", fsync)
    with pytest.raises(checksums.ChecksumCancelled):
        checksums.create_manifest(tree, manifest, replace=True, cancel=cancel)
    assert manifest.read_bytes() == before
    assert not list(tmp_path.glob(".*.pending"))


@pytest.mark.parametrize(("replace", "fail_cleanup"), [(False, False), (True, False), (False, True)])
def test_interrupt_after_publication_retains_manifest_and_syncs_directory(tree, tmp_path, monkeypatch, capsys, replace, fail_cleanup):
    manifest = tmp_path / "baseline.gz"
    if replace:
        checksums.create_manifest(tree, manifest)
    (tree / "added").touch()
    operation = "replace" if replace else "link"
    publish = getattr(files.os, operation)
    remove_pending = files._remove_pending
    sync = files.os.fsync
    synced_directories = []

    def interrupt(*args, **kwargs):
        publish(*args, **kwargs)
        raise KeyboardInterrupt

    def cleanup(*args):
        if fail_cleanup:
            raise OSError("injected cleanup failure")
        remove_pending(*args)

    def record_sync(fd):
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            synced_directories.append(os.fstat(fd).st_ino)
        sync(fd)

    monkeypatch.setattr(files.os, operation, interrupt)
    monkeypatch.setattr(files, "_remove_pending", cleanup)
    monkeypatch.setattr(files.os, "fsync", record_sync)
    args = ["create", str(tree), str(manifest)]
    if replace:
        args.append("--replace")
    assert cli.main(args) == 130
    diagnostic = capsys.readouterr().err
    assert str(manifest.resolve()) in diagnostic
    if fail_cleanup:
        assert "injected cleanup failure" in diagnostic
    assert synced_directories == [tmp_path.stat().st_ino]
    assert checksums.verify_manifest(tree, manifest).matches
    pending = list(tmp_path.glob(".*.pending"))
    if fail_cleanup:
        assert len(pending) == 1
        assert pending[0].samefile(manifest)
    else:
        assert not pending


@pytest.mark.parametrize("at_link", [True, False])
def test_cooperative_cancel_reports_the_publication_boundary(tree, tmp_path, monkeypatch, at_link):
    manifest = tmp_path / "baseline.gz"
    cancel = threading.Event()
    link = files.os.link
    sync = files.os.fsync

    def publish(*args, **kwargs):
        link(*args, **kwargs)
        if at_link:
            cancel.set()

    def sync_directory(fd):
        sync(fd)
        if not at_link and stat.S_ISDIR(os.fstat(fd).st_mode):
            cancel.set()

    monkeypatch.setattr(files.os, "link", publish)
    monkeypatch.setattr(files.os, "fsync", sync_directory)
    if at_link:
        with pytest.raises(checksums.ChecksumCancelled) as failure:
            checksums.create_manifest(tree, manifest, cancel=cancel)
        assert str(manifest.resolve()) in str(failure.value)
    else:
        assert checksums.create_manifest(tree, manifest, cancel=cancel).files == 0
    assert cancel.is_set()
    assert checksums.verify_manifest(tree, manifest).matches
    assert not list(tmp_path.glob(".*.pending"))


@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM])
def test_cli_signals_during_scan_preserve_baseline(tree, tmp_path, number):
    manifest = tmp_path / "baseline.gz"
    checksums.create_manifest(tree, manifest)
    before = manifest.read_bytes()
    code = """
import sys
import tempfile
import time
from la_dev_codex_plugins.directory_checksums import _models, cli

def wait_for_signal(_root, _rules, _jobs, cancel, _parent):
    print("scan entered", flush=True)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        _models.check_cancel(cancel)
        time.sleep(0.01)
    return iter(())

cli.core._scan = wait_for_signal
raise SystemExit(cli.main())
"""
    environment = dict(os.environ, PYTHONPATH=str(pathlib.Path(checksums.__file__).resolve().parents[2]))
    command = [sys.executable, "-B", "-c", code, "create", str(tree), str(manifest), "--replace"]
    with subprocess.Popen(command, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        assert child.stdout is not None
        try:
            assert select.select([child.stdout], [], [], 5)[0]
            assert child.stdout.readline() == b"scan entered\n"
            child.send_signal(number)
            _, stderr = child.communicate(timeout=5)
        finally:
            if child.poll() is None:
                child.kill()
                child.communicate(timeout=5)
        assert child.returncode == 130, stderr
    assert manifest.read_bytes() == before
    assert not list(tmp_path.glob(".*.pending"))


@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM])
@pytest.mark.parametrize("action", ["verify", "compare"])
@pytest.mark.parametrize("stream", [False, True])
def test_cli_signals_interrupt_comparisons_with_full_stdout(tree, tmp_path, number, action, stream):
    baseline, updated = tmp_path / "baseline.gz", tmp_path / "updated.gz"
    checksums.create_manifest(tree, baseline)
    (tree / "added").touch()
    checksums.create_manifest(tree, updated)
    code = """
import sys
import tempfile
from la_dev_codex_plugins.directory_checksums import cli

original = cli._difference
def ready(value, write_line):
    print("ready", file=sys.stderr, flush=True)
    original(value, write_line)

cli._difference = ready
raise SystemExit(cli.main())
"""
    arguments = [tree, baseline] if action == "verify" else [baseline, updated]
    command = [sys.executable, "-B", "-c", code, action, *map(str, arguments)]
    if stream:
        command.append("--list-differences")
    environment = dict(os.environ, PYTHONPATH=str(pathlib.Path(checksums.__file__).resolve().parents[2]))
    read_fd, write_fd = os.pipe()
    try:
        os.set_blocking(write_fd, False)
        for size in (4096, 1):
            with contextlib.suppress(BlockingIOError):
                while True:
                    os.write(write_fd, b"x" * size)
        os.set_blocking(write_fd, True)
        with subprocess.Popen(command, env=environment, stdout=write_fd, stderr=subprocess.PIPE) as child:
            assert child.stderr is not None
            try:
                assert select.select([child.stderr], [], [], 5)[0]
                assert child.stderr.readline() == b"ready\n"
                with pytest.raises(subprocess.TimeoutExpired):
                    child.wait(timeout=0.1)
                child.send_signal(number)
                _, stderr = child.communicate(timeout=5)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.communicate(timeout=5)
            assert child.returncode == 130, stderr
    finally:
        os.close(write_fd)
        os.close(read_fd)


def test_changing_file_and_special_file_fail_cleanly(tree, tmp_path, monkeypatch):
    payload = tree / "payload"
    payload.write_bytes(b"abc")
    manifest = tmp_path / "baseline.gz"
    read = scan.os.read

    def change(fd, length):
        data = read(fd, length)
        payload.write_bytes(b"new")
        return data

    with monkeypatch.context() as patch:
        patch.setattr(scan.os, "read", change)
        with pytest.raises(checksums.DirectoryChecksumError, match="changed"):
            checksums.create_manifest(tree, manifest)
    os.mkfifo(tree / "pipe")
    with pytest.raises(checksums.DirectoryChecksumError, match="special file"):
        checksums.create_manifest(tree, manifest)
    assert not manifest.exists()
    assert not list(tmp_path.glob(".*.pending"))


def test_cli_status_codes_and_escaped_output(tree, tmp_path, capsys):
    old, new = str(tmp_path / "before.gz"), str(tmp_path / "after.gz")
    assert cli.main(["create", str(tree), old]) == 0
    (tree / "newline\nfile").touch()
    assert cli.main(["verify", str(tree), old, "--list-differences"]) == 2
    assert "newline\\nfile" in capsys.readouterr().out
    assert cli.main(["create", str(tree), new]) == 0
    assert cli.main(["compare", new, new]) == 0
    assert cli.main(["verify", str(tree), old, "--jobs", "0"]) == 1
    with pytest.raises(SystemExit) as error:
        cli.main(["compare", old])
    assert error.value.code == 1


def test_hashing_finished_before_subtree_is_rechecked(tree, tmp_path, monkeypatch):
    folder = tree / "subtree"
    folder.mkdir()
    (folder / "file").write_bytes(b"old")
    manifest = tmp_path / "baseline.gz"
    checksums.create_manifest(tree, manifest)
    hash_original = scan._hash_file

    def hash_then_move(*args):
        row = hash_original(*args)
        folder.rename(tmp_path / "original")
        folder.mkdir()
        (folder / "file").write_bytes(b"new")
        return row

    monkeypatch.setattr(scan, "_hash_file", hash_then_move)
    with pytest.raises(checksums.DirectoryChecksumError, match="Directory was replaced"):
        checksums.verify_manifest(tree, manifest)


@pytest.mark.parametrize("replace", [False, True])
def test_parent_moved_into_excluded_source_is_refused(tree, tmp_path, monkeypatch, replace):
    parent = tmp_path / "destination"
    parent.mkdir()
    baseline = parent / "baseline.gz"
    if replace:
        checksums.create_manifest(tree, baseline, exclude_paths=["hidden"])
    original = baseline.read_bytes() if replace else None
    sync = files.os.fsync

    def move_parent(fd):
        sync(fd)
        moved = tree / "hidden"
        parent.rename(moved)
        parent.symlink_to(moved, target_is_directory=True)

    monkeypatch.setattr(files.os, "fsync", move_parent)
    with pytest.raises(checksums.DirectoryChecksumError, match="outside"):
        checksums.create_manifest(tree, baseline, exclude_paths=["hidden"], replace=replace)
    if replace:
        assert baseline.read_bytes() == original
    else:
        assert not baseline.exists()
    assert not list(parent.glob(".*.pending"))


def test_replacement_does_not_remove_unrelated_file(tree, tmp_path):
    target = tmp_path / "private-config"
    target.write_bytes(b"not a manifest")
    target.chmod(0o600)
    with pytest.raises(checksums.DirectoryChecksumError):
        checksums.create_manifest(tree, target, replace=True)
    assert target.read_bytes() == b"not a manifest"


def test_restrict_pending_mode_through_publication(tree, tmp_path, monkeypatch):
    sync = files.os.fsync

    def widen(fd):
        sync(fd)
        os.fchmod(fd, 0o644)

    monkeypatch.setattr(files.os, "fsync", widen)
    target = tmp_path / "baseline.gz"
    with pytest.raises(checksums.DirectoryChecksumError, match="mode"):
        checksums.create_manifest(tree, target)
    assert not target.exists()
    assert not list(tmp_path.glob(".*.pending"))


@pytest.mark.parametrize("failure", ["stat", "wrap"])
def test_failed_pending_acquisition_releases_descriptor(tree, tmp_path, monkeypatch, failure):
    open_file, stat_file, wrap_file = files.os.open, files.os.fstat, files.os.fdopen
    pending = []

    def track(name, *args, **kwargs):
        fd = open_file(name, *args, **kwargs)
        if str(name).endswith(".pending"):
            pending.append(fd)
        return fd

    def fail_stat(fd):
        if pending and fd == pending[0] and len(pending) == 1:
            pending.append(fd)
            raise OSError("injected first fstat failure")
        return stat_file(fd)

    def fail_wrap(fd, mode):
        if mode == "w+b":
            raise OSError("injected fdopen failure")
        return wrap_file(fd, mode)

    monkeypatch.setattr(files.os, "open", track)
    if failure == "stat":
        monkeypatch.setattr(files.os, "fstat", fail_stat)
    else:
        monkeypatch.setattr(files.os, "fdopen", fail_wrap)
    with pytest.raises(checksums.DirectoryChecksumError, match="injected"):
        checksums.create_manifest(tree, tmp_path / "baseline.gz")
    with pytest.raises(OSError) as error:  # noqa: PT011 - check the numeric errno below
        stat_file(pending[0])
    assert error.value.errno == errno.EBADF
    assert not list(tmp_path.glob(".*.pending"))


def test_failed_executor_submission_disowns_queued_file(tree, tmp_path, monkeypatch):
    (tree / "one").touch()
    queued = []

    def fail_submit(_executor, function, *args):
        queued.append((function, args))
        raise RuntimeError("injected worker start failure")

    monkeypatch.setattr(scan.concurrent.futures.ThreadPoolExecutor, "submit", fail_submit)
    with pytest.raises(checksums.DirectoryChecksumError, match="worker start failure"):
        checksums.create_manifest(tree, tmp_path / "baseline.gz")
    assert len(queued) == 1
    function, args = queued[0]
    with pytest.raises(checksums.ChecksumCancelled):
        function(*args)
    assert not list(tmp_path.glob(".*.pending"))


def test_regular_file_reported_size_must_match_eof(tree, tmp_path, monkeypatch):
    (tree / "empty").touch()
    monkeypatch.setattr(scan.os, "read", lambda _fd, _size: b"extra")
    with pytest.raises(checksums.DirectoryChecksumError, match="reported size"):
        checksums.create_manifest(tree, tmp_path / "baseline.gz")


def test_manifest_integer_limit_is_independent_of_python_limit(tree, tmp_path):
    (tree / "empty").touch()
    manifest = tmp_path / "baseline.gz"
    checksums.create_manifest(tree, manifest)
    contents = gzip.decompress(manifest.read_bytes())
    manifest.write_bytes(gzip.compress(contents.replace(b'"size":0', b'"size":' + b"9" * 33)))
    with pytest.raises(checksums.DirectoryChecksumError, match="32 decimal digits"):
        checksums.compare_manifests(manifest, manifest)


def test_empty_gzip_members_and_trailer_cancellation(tree, tmp_path):
    baseline = tmp_path / "baseline.gz"
    checksums.create_manifest(tree, baseline)
    data = baseline.read_bytes()
    padded = tmp_path / "padded.gz"
    padded.write_bytes(data + b"\0" * 16 + gzip.compress(b""))
    assert checksums.compare_manifests(baseline, padded).matches

    cancel = threading.Event()

    class CancelAtPadding(io.BytesIO):
        def read(self, size=-1):
            if self.tell() >= len(data):
                cancel.set()
            return super().read(1024 if size < 0 else min(1024, size))

    raw = CancelAtPadding(data + b"\0" * 65536)
    with codec.open_gzip(raw, cancel) as stream:
        reader = codec.Reader(stream)
        with pytest.raises(checksums.ChecksumCancelled):
            list(reader.entries(cancel))
    assert raw.tell() < len(data) + 65536


def test_locale_stable_manifest_and_ascii_difference_output(tree, tmp_path):
    filename = "caf\u00e9"
    (tree / filename).write_bytes(b"old")
    module = [sys.executable, "-B", "-m", "la_dev_codex_plugins.directory_checksums.cli"]
    environment = dict(os.environ, LC_ALL="C", PYTHONCOERCECLOCALE="0", PYTHONIOENCODING="ascii:strict", PYTHONPATH=str(pathlib.Path(checksums.__file__).resolve().parents[2]))
    ascii_manifest = tmp_path / "ascii.gz"
    utf8_manifest = tmp_path / "utf8.gz"
    subprocess.run([*module, "create", str(tree), str(ascii_manifest)], env=dict(environment, PYTHONUTF8="0"), check=True, capture_output=True)
    subprocess.run([*module, "create", str(tree), str(utf8_manifest)], env=dict(environment, PYTHONUTF8="1"), check=True, capture_output=True)
    assert ascii_manifest.read_bytes() == utf8_manifest.read_bytes()
    assert rows(ascii_manifest)[1]["path"] == filename

    (tree / filename).write_bytes(b"new")
    for options in ([], ["--list-differences"]):
        result = subprocess.run([*module, "verify", str(tree), str(utf8_manifest), *options], env=dict(environment, PYTHONUTF8="0"), check=False, capture_output=True)
        assert result.returncode == 2, result.stderr
        assert b"caf\\xe9" in result.stdout


def test_incomplete_replace_flag_is_a_usage_error(tree, tmp_path):
    target = tmp_path / "baseline.gz"
    checksums.create_manifest(tree, target)
    before = target.read_bytes()
    (tree / "new").touch()
    with pytest.raises(SystemExit) as failure:
        cli.main(["create", str(tree), str(target), "--rep"])
    assert failure.value.code == 1
    assert target.read_bytes() == before
