#!/usr/bin/env python3
"""Dependency-free smoke checks for supported operating systems and Python 3.6+."""

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import wave

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[2]
PERFORM_SCRIPTS = REPOSITORY_ROOT / "plugins" / "toolkit" / "skills" / "perform" / "scripts"
TOOLKIT_ROOT = REPOSITORY_ROOT / "plugins" / "toolkit"
ACTIVATE = REPOSITORY_ROOT / "activate.sh"
LOUPE_RUNNER = REPOSITORY_ROOT / "plugins" / "la-review" / "skills" / "loupe" / "scripts" / "run_reviewers.py"


def run(command, environment, timeout=20):
    """Run one smoke command and require successful UTF-8 output."""
    completed = subprocess.run(
        command,
        cwd=str(REPOSITORY_ROOT),
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
    )
    stdout = completed.stdout.decode("utf-8", errors="replace")
    stderr = completed.stderr.decode("utf-8", errors="replace")
    if completed.returncode != 0:
        raise AssertionError("Command failed with exit code {}: {!r}\nstdout:\n{}\nstderr:\n{}".format(completed.returncode, command, stdout, stderr))
    return stdout


def load_module(name, path):
    """Load one shipped script as an importable module."""
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise AssertionError("Could not load {}".format(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def smoke_perform_scripts(environment, temporary_root):
    """Exercise action discovery, inspection, and atomic catalogue output."""
    listing = json.loads(run([sys.executable, str(PERFORM_SCRIPTS / "list_perform_actions.py"), "--cwd={}".format(REPOSITORY_ROOT)], environment))
    selectors = {variant["selector"] for variant in listing["variants"]}
    assert "check-cross-platform[agnostic]" in selectors

    inspection = json.loads(
        run(
            [
                sys.executable,
                str(PERFORM_SCRIPTS / "get_perform_action.py"),
                "--inspect=check-cross-platform[agnostic]",
                "--cwd={}".format(REPOSITORY_ROOT),
            ],
            environment,
        )
    )
    assert inspection["mode"] == "default"
    assert inspection["prompt_vars"]["OSList"]

    catalogue_path = temporary_root / "action_catalogue.md"
    command = [
        sys.executable,
        str(PERFORM_SCRIPTS / "write_perform_action_catalogue.py"),
        "--output={}".format(catalogue_path),
        "--cwd={}".format(REPOSITORY_ROOT),
    ]
    first = json.loads(run(command, environment))
    second = json.loads(run(command, environment))
    assert first["changed"] is True
    assert second["changed"] is False
    assert catalogue_path.read_bytes().startswith(b"<!-- toolkit-perform-action-catalogue:v1 -->\n")


def smoke_activated_launcher(environment):
    """Exercise the source activation script and isolated launcher bootstrap."""
    command = [
        "bash",
        "-c",
        'source "$1" && CODEX_PERFORM_PYTHON="$2" codex-perform list --plugin-root "$3" --codex "$2" --json',
        "supported-platform-smoke",
        str(ACTIVATE),
        sys.executable,
        str(TOOLKIT_ROOT),
    ]
    payload = json.loads(run(command, environment))
    assert any(variant["name"] == "check-cross-platform" for variant in payload["variants"])


def smoke_watch(environment, temporary_root):
    """Exercise private Watch state, reusable snapshots, and stale-event admission."""
    script = REPOSITORY_ROOT / "plugins" / "la-watch" / "skills" / "watch" / "scripts" / "watch.py"
    run([str(script), "--help"], environment)
    watch = load_module("platform_watch", script)
    thread = "11111111-1111-4111-8111-111111111111"
    store = watch.Store(temporary_root / "watch home")
    try:
        assert watch.readiness(store, None)["next_action"] == "select-thread"
        store.activate(thread)
        watch.hook(store, {"session_id": thread, "hook_event_name": "UserPromptSubmit", "prompt": "Begin"})
        condition = temporary_root / "condition.py"
        condition.write_text('import json\nprint(json.dumps({"ready": True}), flush=True)\n', encoding="utf-8")
        args = watch.parser().parse_args(["start", "--after", "1h", "--label", "Smoke", "--codex", sys.executable, "--probe-python", str(condition)])
        definition = watch.build_spec(args)
        assert definition["deadline"]["after"] == 3600
        assert definition["condition"]["source"] == condition.read_text(encoding="utf-8")
        result = watch.command([sys.executable, "-c", 'print(\'{"ready":true,"trigger":"finished"}\')'], env=environment)
        assert result["returncode"] == 0
        assert watch.event_record(result["stdout"].encode("utf-8"))["trigger"] == "finished"
        assert watch.hook(store, {"session_id": thread, "hook_event_name": "UserPromptSubmit", "prompt": '{"la_watch":1,"id":"obsolete"}'})["decision"] == "block"
        assert watch.absolute("2026-12-06T09:00:00+01:00") == watch.absolute("2026-12-06T08:00:00Z")
    finally:
        store.close()
    left, right = socket.socketpair()
    connection = object.__new__(watch.HookConnection)
    connection.socket, connection.budget, connection.received = left, watch.Budget(2), 0
    try:
        payload = b'{"ready":true}'
        right.sendall(bytes((129, len(payload))) + payload)
        assert connection.message() == {"ready": True}
    finally:
        connection.close()
        right.close()
    bootstrap_home = temporary_root / "watch bootstrap home"
    assert watch.unenrolled_prompt(bootstrap_home, {"session_id": thread, "turn_id": thread})
    cache = watch.Bootstrap(bootstrap_home)
    receipt = cache.candidate(thread)
    assert receipt is not None
    assert not (cache.root / "state.sqlite").exists()
    with contextlib.closing(watch.Store(bootstrap_home)) as state:

        class ReadyManager:
            """Acknowledge startup without creating a service or delivering an event."""

            backend = "systemd"
            domain = ""

            def available(self):
                pass

            def service(self, generation):
                return "smoke-" + generation

            def start(self, record, _folder, _environment):
                state.waiting(record["id"])

        original_inspect, original_queue = watch.inspect_session, watch.queue_supported
        try:
            watch.inspect_session = lambda *_args, **_kwargs: watch.SessionInspection({"state": "trusted"}, thread)
            watch.queue_supported = lambda _executable: True
            armed = watch.arm(state, ReadyManager(), thread, definition)
            assert state.ready(thread)
            assert armed["phase"] == "waiting"
            assert state.current(thread, armed["id"])
            state.cancel(thread)
        finally:
            watch.inspect_session, watch.queue_supported = original_inspect, original_queue
    assert cache.candidate(thread) is None


def smoke_bounded_process(environment):
    """Exercise POSIX process-group timeout and pipe cleanup behavior."""
    sys.path.insert(0, str(REPOSITORY_ROOT / "src"))
    try:
        process_module = importlib.import_module("la_dev_codex_plugins._process")
    finally:
        sys.path.pop(0)
    result = process_module.run_bounded_process(
        [sys.executable, "-c", "import time; time.sleep(5)"],
        str(REPOSITORY_ROOT),
        environment,
        timeout=0.05,
        output_limit=4096,
    )
    assert result.timed_out is True
    assert result.capture_incomplete is False


def smoke_release_checksums(temporary_root):
    """Exercise pure UTF-8/LF checksum output and atomic final placement."""
    sys.path.insert(0, str(REPOSITORY_ROOT / "src"))
    try:
        release_checksums = importlib.import_module("la_dev_codex_plugins.release_checksums")
    finally:
        sys.path.pop(0)
    if "pytest" in sys.modules:
        raise AssertionError("Dependency-free checksum smoke unexpectedly imported pytest")
    unicode_basename = "r\u00e9lease.whl"
    try:
        os.fsencode(unicode_basename)
    except UnicodeEncodeError:
        artifact_basename = "release.whl"
        try:
            release_checksums.generate_sha256_manifest(temporary_root / unicode_basename)
        except release_checksums.ReleaseChecksumError as exc:
            if not isinstance(exc.__cause__, UnicodeEncodeError):
                raise AssertionError("Checksum smoke did not preserve the filesystem encoding failure") from exc
        else:
            raise AssertionError("Checksum smoke accepted a filename that the filesystem encoding cannot represent")
    else:
        artifact_basename = unicode_basename
    artifact = temporary_root / artifact_basename
    artifact_data = b"supported platform release artifact\n"
    artifact.write_bytes(artifact_data)
    output = temporary_root / "SHA256SUMS"
    output.write_bytes(b"stale manifest\n")
    manifest = release_checksums.write_sha256_manifest(artifact, output)
    expected = "{}  {}\n".format(hashlib.sha256(artifact_data).hexdigest(), artifact_basename)
    assert manifest == expected
    assert output.read_bytes() == expected.encode("utf-8")
    assert not list(temporary_root.glob(".la-dev-release-checksums-*.tmp"))

    symlink = temporary_root / "release-symlink.whl"
    hardlink = temporary_root / "release-hardlink.whl"
    symlink.symlink_to(artifact)
    os.link(str(artifact), str(hardlink))

    def assert_duplicate_rejected(duplicate):
        try:
            release_checksums.generate_sha256_manifest((artifact, duplicate))
        except release_checksums.ReleaseChecksumError:
            return
        raise AssertionError("Checksum smoke accepted duplicate artifact identity: {}".format(duplicate))

    for duplicate in (symlink, hardlink):
        assert_duplicate_rejected(duplicate)

    alias_output = temporary_root / "hardlinked-output"
    os.link(str(artifact), str(alias_output))
    try:
        release_checksums.write_sha256_manifest(artifact, alias_output)
    except release_checksums.ReleaseChecksumError:
        pass
    else:
        raise AssertionError("Checksum smoke accepted an output hard-linked to its artifact")
    assert artifact.read_bytes() == alias_output.read_bytes() == artifact_data


def smoke_directory_checksums(temporary_root):
    """Exercise the portable directory scanner, manifest codec, and saved comparison."""
    sys.path.insert(0, str(REPOSITORY_ROOT / "src"))
    try:
        checksums = importlib.import_module("la_dev_codex_plugins.directory_checksums")
    finally:
        sys.path.pop(0)
    root = temporary_root / "checksum-tree"
    root.mkdir()
    folder = root / "empty"
    folder.mkdir()
    excluded = root / ".skip"
    excluded.mkdir()
    (excluded / "untracked").touch()
    target = root / os.fsdecode(b"caf\xc3\xa9")
    target.write_bytes(b"fixture")
    (root / "link").symlink_to("missing")
    first = temporary_root / "tree-before.jsonl.gz"
    second = temporary_root / "tree-after.jsonl.gz"
    summary = checksums.create_manifest(root, first, exclude_dir_names=(".skip",), jobs=2)
    assert (summary.files, summary.directories, summary.symlinks, summary.bytes) == (1, 1, 1, 7)
    assert checksums.verify_manifest(root, first).matches
    target.write_bytes(b"changed")
    differences = []
    changes = checksums.verify_manifest(root, first, jobs=2, on_difference=differences.append)
    assert (changes.added, changes.missing, changes.changed) == (0, 0, 1)
    assert [entry.path for entry in differences] == ["caf\u00e9"]
    checksums.create_manifest(root, second, exclude_dir_names=(".skip",))
    assert checksums.compare_manifests(first, second) == changes
    checksums.create_manifest(root, first, exclude_dir_names=(".skip",), replace=True)
    assert checksums.compare_manifests(first, second).matches


def smoke_sqlite_snapshot(temporary_root):
    """Capture committed WAL data as a standalone rollback-journal database."""
    sys.path.insert(0, str(REPOSITORY_ROOT / "src"))
    try:
        snapshots = importlib.import_module("la_dev_codex_plugins.sqlite_snapshot")
    finally:
        sys.path.pop(0)
    source = temporary_root / "sqlite source #?.db"
    output = temporary_root / "sqlite snapshot #?.db"
    with contextlib.closing(sqlite3.connect(str(source))) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.execute("CREATE TABLE entries(value)")
        writer.execute("INSERT INTO entries VALUES (42)")
        writer.commit()
        writer.execute("INSERT INTO entries VALUES (99)")
        result = snapshots.create_snapshot(source, output, timeout=15)
        assert result.size > 0
        assert not list(temporary_root.glob("sqlite snapshot*.db-*"))
    with contextlib.closing(sqlite3.connect(output.as_uri() + "?mode=ro", uri=True)) as reader:
        assert reader.execute("PRAGMA journal_mode").fetchone() == ("delete",)
        assert reader.execute("SELECT value FROM entries").fetchall() == [(42,)]

    def compare(left, right):
        return (left > right) - (left < right)

    collation_source = temporary_root / "sqlite-custom-collation.db"
    with contextlib.closing(sqlite3.connect(str(collation_source))) as writer:
        assert writer.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",)
        writer.create_collation("smoke_collation", compare)
        writer.execute("CREATE TABLE names(value TEXT COLLATE smoke_collation)")
        writer.execute("CREATE INDEX smoke_names ON names(value)")
        writer.execute("INSERT INTO names VALUES ('snapshot')")
        writer.commit()
    candidate = temporary_root / "sqlite-limited.db"
    candidate.touch(mode=0o600)
    identity = candidate.stat()
    limits = snapshots.SnapshotPolicy(timeout=15)
    result = snapshots.capture_into_empty(collation_source, candidate, expected_identity=(identity.st_dev, identity.st_ino), limits=limits, allow_missing_collation="smoke_collation")
    assert result.check is None
    assert not list(temporary_root.glob("sqlite-limited.db-*"))
    with contextlib.closing(sqlite3.connect(candidate.as_uri() + "?mode=ro", uri=True)) as reader:
        reader.create_collation("smoke_collation", compare)
        assert reader.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert reader.execute("SELECT value FROM names").fetchall() == [("snapshot",)]

    smoke_closed_wal_source(snapshots, temporary_root)


def smoke_closed_wal_source(snapshots, temporary_root):
    """Check a settled WAL database against the system SQLite on macOS."""
    fixture = temporary_root / "sqlite-wal-writer.db"
    with contextlib.closing(sqlite3.connect(str(fixture))) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        writer.executescript("CREATE TABLE entries(value); INSERT INTO entries VALUES (42);")
        assert writer.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() == (0, 0, 0)

    # The writer checkpointed all committed pages before closing. Give each
    # read-only probe its own copy of this synthetic main file and no sidecars.
    data = fixture.read_bytes()
    assert data[18:20] == b"\x02\x02"
    source = temporary_root / "sqlite-closed-wal.db"
    source.write_bytes(data)
    output = temporary_root / "sqlite-closed-wal-snapshot.db"
    try:
        result = snapshots.create_snapshot(source, output, timeout=15)
    except snapshots.SnapshotError as error:
        if sys.platform != "darwin" or str(error) != "SQLite Online Backup failed (SQLite code 14)":
            raise
        control = temporary_root / "sqlite-closed-wal-control.db"
        control.write_bytes(data)
        query = subprocess.run(
            ["/usr/bin/sqlite3", "-readonly", str(control), "SELECT value FROM entries"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=15,
            check=False,
        )
        if query.returncode == 0 or b"unable to open database file" not in query.stderr.lower():
            raise AssertionError("Apple SQLite did not reproduce the snapshot open failure: {!r} {!r}".format(query.stdout, query.stderr)) from error
        assert not output.exists()
        assert not list(temporary_root.glob(output.name + "-*"))
        assert not list(temporary_root.glob(".la-dev-sqlite-snapshot-*"))
        assert source.read_bytes() == data
        print("Apple SQLite also refused the closed WAL control without sidecars. No snapshot was published.")

        # Use the same committed data and output path to exercise staging and
        # publication with a source that needs no WAL coordination.
        readable = temporary_root / "sqlite-readable-control.db"
        readable.write_bytes(data)
        with contextlib.closing(sqlite3.connect(str(readable))) as writer:
            assert writer.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",)
        result = snapshots.create_snapshot(readable, output, timeout=15)

    assert result.check == "quick"
    assert not list(temporary_root.glob(output.name + "-*"))
    assert not list(temporary_root.glob(".la-dev-sqlite-snapshot-*"))
    with contextlib.closing(sqlite3.connect(output.as_uri() + "?mode=ro", uri=True)) as reader:
        assert reader.execute("PRAGMA journal_mode").fetchone() == ("delete",)
        assert reader.execute("SELECT value FROM entries").fetchall() == [(42,)]
    assert source.read_bytes() == data


def smoke_loupe_runner():
    """Exercise Loupe's Bash launch, native exit observation, and JSON capture."""
    runner = load_module("supported_platform_loupe_runner", LOUPE_RUNNER)
    runner.PROCESS_TERMINATION_SECONDS = 0.05
    reviewers = (runner.Reviewer("smoke", "printf smoke", "{review_scope}"),)
    stdout = io.StringIO()
    with contextlib.redirect_stdout(stdout):
        exit_code = runner.main(["supported-platform smoke"], reviewers=reviewers, environment={})
    assert exit_code == 0, stdout.getvalue()
    payload = json.loads(stdout.getvalue())
    assert payload["reviewers"][0]["stdout"] == "smoke"
    assert payload["reviewers"][0]["session_id"] is None
    assert payload["reviewers"][0]["session_log_path"] is None

    run = runner.ReviewerRun(reviewers[0], "printf deadline")
    observer = runner.ReviewerExits()
    try:
        run.launch()
        observer.register(run)
        deadline = time.monotonic() + 3
        while not run.process_exited and time.monotonic() < deadline:
            observer.poll((run,))
            time.sleep(0.01)
        assert run.process_exited
        assert run.return_code() is None
        runner.wait_for_reviewer_runs((run,), 0)
        assert run.result()["status"] == "succeeded"
        assert run.result()["stdout"] == "deadline"
    finally:
        observer.close()
        run.close()


def smoke_completion_sound(environment, temporary_root):
    """Exercise standalone synthesis and generated configuration without audio hardware."""
    script = REPOSITORY_ROOT / "scripts" / "codex_turn_ding.py"
    ding = load_module("supported_platform_turn_ding", script)
    state_home = temporary_root / "ding-state"
    state_home.mkdir()
    connection = sqlite3.connect(str(state_home / "state_5.sqlite"))
    try:
        connection.execute("CREATE TABLE threads (id TEXT PRIMARY KEY, source TEXT)")
        connection.execute("INSERT INTO threads VALUES (?, ?)", ("platform-smoke", '"cli"'))
        connection.commit()
    finally:
        connection.close()
    payload = json.dumps({"type": "agent-turn-complete", "thread-id": "platform-smoke"})
    assert ding.notification_note(payload, str(state_home)) == ding.note_index("platform-smoke")
    assert ding.notification_note(json.dumps({"type": "agent-turn-complete", "thread-id": "ephemeral"}), str(state_home)) is None
    assert 0 <= ding.note_index("platform-smoke") < 13
    path = temporary_root / "ding.wav"
    ding.write_tone(path, 0, 0.85)
    with wave.open(str(path), "rb") as sound:
        assert sound.getnchannels() == 1
        assert sound.getsampwidth() == 2
        assert sound.getframerate() == 44100
        assert sound.getnframes() == 59535
    entry = run([sys.executable, "-I", str(script), "--print-config"], environment)
    assert entry.startswith("notify = [")
    command = [str(pathlib.Path(sys.executable).absolute()), "-I", str(script.resolve())]
    assert run([*command, "{}"], environment) == ""


def smoke_deployment_receipt(environment, temporary_root):
    """Check receipt preparation and the optional workspace test suite."""
    verifier = TOOLKIT_ROOT / "skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/scripts/verify-deployment/verify-deployment.py"
    target = temporary_root / "receipt target"
    content = b"deployment fixture"
    target.write_bytes(content)
    target.chmod(0o600)
    receipt = temporary_root / "receipt.json"
    candidate = run([sys.executable, "-B", str(verifier), "--candidate", str(target)], environment)
    assert json.loads(candidate) == {"version": 1, "files": [{"path": str(target), "mode": 0o600, "sha256": hashlib.sha256(content).hexdigest()}]}
    receipt.write_text(candidate, encoding="utf-8")
    result = run([sys.executable, "-B", str(verifier), "--receipt", str(receipt)], environment)
    assert json.loads(result) == {"matches": True, "changed": []}
    suite = verifier.with_name("test_verify_deployment.py")
    run([sys.executable, "-B", str(suite)], dict(environment, TMPDIR=str(temporary_root)))


def smoke_argparse_completion(environment, temporary_root):
    """Test packaged rendering and Bash execution with the platform shell."""
    sys.path.insert(0, str(REPOSITORY_ROOT / "src"))
    try:
        argparse_completion = importlib.import_module("la_dev_codex_plugins.argparse_completion")
    finally:
        sys.path.pop(0)
    parser = argparse.ArgumentParser()
    children = parser.add_subparsers()
    child = children.add_parser("copy", aliases=("cp",))
    child.add_argument("--format", choices=("plain text", "json"))
    script = temporary_root / "completion.bash"
    source = argparse_completion.render_bash(parser, command="smoke-tool")
    script.write_text(source, encoding="utf-8")
    bash = "/bin/bash"
    command = r"""
source "$1" || exit
COMP_LINE='smoke-tool cp --format=pl'
COMP_POINT=${#COMP_LINE}
read -r _ _ _ _ handler _ <<< "$(complete -p smoke-tool)"
"$handler" smoke-tool pl
[[ ${#COMPREPLY[@]} == 1 && ${COMPREPLY[0]} == 'plain\ text ' ]]
"""
    run([bash, "--noprofile", "--norc", "-c", command, "completion", str(script)], environment)


def main():
    """Run every dependency-free supported-platform smoke check."""
    if sys.version_info < (3, 6):
        raise AssertionError("Python 3.6+ is required")
    sys.dont_write_bytecode = True
    with tempfile.TemporaryDirectory(prefix="la-dev-codex-plugins-smoke-") as temporary_directory:
        temporary_root = pathlib.Path(temporary_directory)
        codex_home = temporary_root / "codex-home"
        home = temporary_root / "home"
        codex_home.mkdir()
        home.mkdir()
        environment = dict(os.environ)
        environment.update(
            {
                "CODEX_HOME": str(codex_home),
                "HOME": str(home),
                "PYTHONDONTWRITEBYTECODE": "1",
            }
        )
        smoke_perform_scripts(environment, temporary_root)
        smoke_activated_launcher(environment)
        smoke_watch(environment, temporary_root)
        smoke_bounded_process(environment)
        smoke_release_checksums(temporary_root)
        smoke_directory_checksums(temporary_root)
        smoke_sqlite_snapshot(temporary_root)
        smoke_deployment_receipt(environment, temporary_root)
        smoke_loupe_runner()
        smoke_completion_sound(environment, temporary_root)
        smoke_argparse_completion(environment, temporary_root)
    print("Supported-platform smoke checks passed on {} with Python {}.{}.{}.".format(sys.platform, *sys.version_info[:3]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
