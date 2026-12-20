"""Public directory-manifest behavior and filesystem regressions."""

import errno
import gzip
import hashlib
import io
import json
import os
import pathlib
import subprocess
import sys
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
