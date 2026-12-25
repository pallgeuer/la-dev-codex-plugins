"""Behavioral coverage for independent Watch lifecycles and prompt admission."""

import base64
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import plistlib
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import types
import uuid

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[5] / "plugins/la-watch/skills/watch/scripts/watch.py"
THREAD = "11111111-1111-4111-8111-111111111111"


@pytest.fixture
def watch(monkeypatch):
    spec = importlib.util.spec_from_file_location("la_watch", str(SCRIPT))
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "inspect_session", lambda *_args, **_kwargs: module.SessionInspection({"state": "unknown"}))
    monkeypatch.setattr(module, "hook_inventory", lambda *_args, **_kwargs: {"state": "unknown", "diagnostic": "Isolated lifecycle test"})
    return module


@pytest.fixture
def store(watch, tmp_path):
    state = watch.Store(tmp_path / "codex home")
    state.activate(THREAD)
    watch.hook(state, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "Begin"})
    yield state
    state.close()


@pytest.fixture
def tools(tmp_path, monkeypatch):
    folder = tmp_path / "tools"
    folder.mkdir()
    target = tmp_path / "submission.json"
    executable = folder / "codex"
    executable.write_text(
        "#!{}\nimport json,pathlib,sys\nif '--help' in sys.argv:\n print('--thread --message --resume')\nelse:\n pathlib.Path({!r}).write_text(json.dumps(sys.argv[1:]))\n".format(
            sys.executable, str(target)
        )
    )
    executable.chmod(0o700)
    for backend in ("gdbus", "osascript"):
        notification = folder / backend
        notification.write_text("#!/bin/sh\nexit 1\n")
        notification.chmod(0o700)
    monkeypatch.setenv("PATH", str(folder) + os.pathsep + os.environ["PATH"])
    return executable, target


class ProcessManager:
    """Isolated worker launcher without real queue delivery or notifications."""

    backend = "systemd"
    domain = ""
    platform = None

    def __init__(self, watch, store):
        self.store = store
        self.watch = watch
        self.processes = {}

    def available(self):
        pass

    def service(self, generation):
        return "test-" + generation

    def start(self, record, folder, environment):
        encoded = base64.urlsafe_b64encode(str(self.store.home).encode()).decode()
        bootstrap = "import importlib.util,sys; spec=importlib.util.spec_from_file_location('watch',sys.argv[1]); module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); module.sys.platform=sys.argv[2] or sys.platform; module.Native=lambda store:type('FakeAdapter',(),{'backend':'systemd','domain':''})(); module.main(sys.argv[3:])"
        self.processes[record["id"]] = subprocess.Popen(
            [sys.executable, "-I", "-c", bootstrap, str(folder / "worker.py"), self.platform or "", "_worker", "--home-b64", encoded, "--id", record["id"]],
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

    def alive(self, record, **_kwargs):
        process = self.processes.get(record["id"])
        return process is not None and process.poll() is None

    def remove(self, record, **_kwargs):
        process = self.processes.get(record["id"])
        if process and process.poll() is None:
            process.terminate()

    def close(self):
        self.store.cancel(THREAD)
        for process in self.processes.values():
            try:
                stdout, stderr = process.communicate(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                stdout, stderr = process.communicate()
            assert process.returncode == 0, (stdout, stderr)


@pytest.fixture
def manager(watch, store):
    native = ProcessManager(watch, store)
    yield native
    native.close()


def definition(watch, tools, *arguments):
    deadline = [] if "--at" in arguments else ["--after", "0.3s"]
    args = watch.parser().parse_args(["start", *deadline, "--label", "Build", "--codex", str(tools[0]), *arguments])
    return watch.build_spec(args)


def finished(store, generation, timeout=8):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        record = store.run(generation)
        if record and record.get("complete"):
            return record
        time.sleep(0.02)
    raise AssertionError("worker did not finish")


def test_timer_queues_compact_event_and_discards_runtime(watch, store, tools, manager):
    armed = watch.arm(store, manager, THREAD, definition(watch, tools))
    record = finished(store, armed["id"])
    assert record["phase"] == "queued"
    assert record["trigger_kind"] == "deadline"
    assert record["queue_accepted"]
    assert record["wake_clean"]
    assert record["notification_error"]
    argv = json.loads(tools[1].read_text())
    assert argv[:3] == ["queue", "--thread", THREAD]
    assert argv[-1] == "--resume"
    prompt = argv[argv.index("--message") + 1]
    event = json.loads(prompt)
    assert event["id"] == armed["id"]
    assert event["trigger"] == "deadline"
    assert len(prompt) < 300
    assert record["spec"] is None
    assert manager.processes[armed["id"]].wait(timeout=8) == 0
    assert not (store.root / "runs" / armed["id"]).exists()
    assert json.loads(store.chat(THREAD)["definition"])["deadline"] == {"after": 0.3}


@pytest.mark.parametrize("mode", ["probe", "stream"])
def test_snapshotted_condition_survives_source_removal(watch, store, tools, manager, tmp_path, mode):
    source = tmp_path / "condition.py"
    source.write_text('import json\nprint(json.dumps({"ready": True, "trigger": "job-ended", "summary": "exit 0"}), flush=True)\n')
    spec = definition(watch, tools, "--" + mode + "-python", str(source), "--after", "5s")
    source.unlink()
    armed = watch.arm(store, manager, THREAD, spec)
    record = finished(store, armed["id"])
    assert record["trigger"] == "job-ended"
    assert record["summary"] == "exit 0"


@pytest.mark.parametrize("source", ["print('invalid')", "raise SystemExit(4)", "print('{}')", "import time; time.sleep(5)"])
def test_broken_probe_triggers_error_immediately(watch, store, tools, manager, source):
    spec = definition(watch, tools, "--after", "10s", "--probe-timeout", "0.15s", "--probe-argv", json.dumps([sys.executable, "-c", source]))
    armed = watch.arm(store, manager, THREAD, spec)
    record = finished(store, armed["id"])
    assert record["trigger"] == "monitoring-error"
    assert record["trigger_kind"] == "monitoring-error"
    assert record["diagnostic"]
    assert record["queue_accepted"]


def test_stream_eof_without_event_is_error(watch, store, tools, manager):
    spec = definition(watch, tools, "--after", "5s", "--stream-argv", json.dumps([sys.executable, "-c", "print('{\"ready\":false}')"]))
    armed = watch.arm(store, manager, THREAD, spec)
    assert finished(store, armed["id"])["trigger"] == "monitoring-error"


def test_blocked_stream_cancellation_never_sends(watch, store, tools, manager):
    spec = definition(watch, tools, "--after", "10s", "--stream-argv", json.dumps([sys.executable, "-c", "import time; time.sleep(20)"]))
    armed = watch.arm(store, manager, THREAD, spec)
    watch.hook(store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "Unrelated question"})
    assert finished(store, armed["id"])["phase"] == "cancelled"
    assert not tools[1].exists()
    assert store.chat(THREAD)["definition"]


def test_rearm_reuses_code_and_supersedes_generation(watch, store, tools, manager):
    spec = definition(watch, tools, "--after", "2s")
    first = watch.arm(store, manager, THREAD, spec)
    second = watch.arm(store, manager, THREAD, json.loads(store.chat(THREAD)["definition"]))
    assert first["id"] != second["id"]
    assert second["deadline"] > first["deadline"]
    assert finished(store, first["id"])["phase"] == "cancelled"
    store.cancel(THREAD)
    finished(store, second["id"])


def test_admission_is_current_exact_and_once(watch, store, tools, manager):
    armed = watch.arm(store, manager, THREAD, definition(watch, tools))
    record = finished(store, armed["id"])
    payload = {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": record["prompt"]}
    assert watch.hook(store, payload) is None
    assert store.chat(THREAD)["admitted"]
    assert watch.hook(store, payload)["decision"] == "block"
    assert watch.hook(store, dict(payload, prompt=record["prompt"] + "\nWhat does this mean?")) is None
    assert not store.chat(THREAD)["valid"]


def test_cancelled_and_missing_receipts_are_obsolete(watch, store, tools, manager):
    armed = watch.arm(store, manager, THREAD, definition(watch, tools))
    record = finished(store, armed["id"])
    store.cancel(THREAD, clear=True)
    assert store.chat(THREAD)["definition"] is None
    payload = {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": record["prompt"]}
    assert watch.hook(store, payload)["decision"] == "block"
    store.db.execute("DELETE FROM chats")
    assert watch.hook(store, payload)["decision"] == "block"


def test_session_start_and_compaction_do_not_cancel(watch, store, tools, manager):
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "5s"))
    for source in ("resume", "compact", "fork"):
        assert watch.hook(store, {"session_id": THREAD, "hook_event_name": "SessionStart", "source": source}) is None
        assert store.current(THREAD, armed["id"])
    store.cancel(THREAD)
    finished(store, armed["id"])


@pytest.mark.parametrize("raw", [b"{}", b'{"ready":1}', b'{"ready":true,"trigger":"bad trigger"}', b"x" * 5000, b"\xff"])
def test_protocol_rejects_malformed_records(watch, raw):
    with pytest.raises((ValueError, UnicodeError)):
        watch.event_record(raw)


def test_protocol_bounds_summary_and_pending(watch):
    assert watch.event_record(b'{"ready":false}') is None
    event = watch.event_record(json.dumps({"ready": True, "summary": "a\n" * 100}).encode())
    assert len(event["summary"]) == 160
    assert "\n" not in event["summary"]


@pytest.mark.parametrize("value", ["0", "-1", "nan", "inf", "1w"])
def test_invalid_duration(watch, value):
    with pytest.raises(ValueError, match=r"\S"):
        watch.duration(value)


def test_deadline_forms_and_expired_rearm(watch, tools):
    assert watch.duration("4h") == 14400
    assert watch.absolute("2026-12-06T09:00:00+01:00") == watch.absolute("2026-12-06T08:00:00Z")
    spec = definition(watch, tools, "--at", "2099-01-01T00:00:00Z")
    args = watch.parser().parse_args(["rearm"])
    assert watch.build_spec(args, spec)["deadline"] == spec["deadline"]
    spec["deadline"] = {"at": 1}
    with pytest.raises(ValueError, match=r"\S"):
        watch.build_spec(args, spec)


def test_hook_revision_required_before_arming(watch, store, tools, manager):
    store.db.execute("UPDATE chats SET hook_revision='old'")
    with pytest.raises(ValueError, match=r"\S"):
        watch.arm(store, manager, THREAD, definition(watch, tools))
    assert not manager.processes


def test_new_prompt_during_preparation_prevents_stale_arm(watch, store, tools, manager, monkeypatch):
    monkeypatch.setattr(manager, "available", lambda: watch.hook(store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "New direction"}))
    with pytest.raises(ValueError, match=r"\S"):
        watch.arm(store, manager, THREAD, definition(watch, tools))
    assert not manager.processes


def test_pending_probe_runs_until_deadline(watch, store, tools, manager):
    spec = definition(watch, tools, "--probe-argv", json.dumps([sys.executable, "-c", "print('{\"ready\":false}')"]), "--poll", "0.05s")
    armed = watch.arm(store, manager, THREAD, spec)
    assert finished(store, armed["id"])["trigger"] == "deadline"


def test_hook_state_failure_preserves_human_input_and_blocks_watch(tmp_path):
    home = tmp_path / "unsafe home"
    home.mkdir()
    (home / "la-watch").mkdir(mode=0o755)
    environment = dict(os.environ, CODEX_HOME=str(home))
    for prompt, blocked in (("Ordinary question", False), ('{"la_watch":1,"id":"old"}', True)):
        payload = json.dumps({"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": prompt}).encode()
        result = subprocess.run([sys.executable, str(SCRIPT), "hook"], env=environment, input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        assert result.returncode == 0
        output = json.loads(result.stdout) if result.stdout else {}
        assert (output.get("decision") == "block") is blocked
        if not blocked:
            assert not output


@pytest.mark.parametrize(
    ("exit_code", "stderr", "phase", "accepted", "wake"), [(0, "", "queued", True, True), (0, "resume warning", "queued", True, False), (2, "failed", "submission-failed", False, False)]
)
def test_queue_receipt_distinguishes_wake_and_delivery(watch, store, tools, manager, exit_code, stderr, phase, accepted, wake):
    executable = tools[0]
    original = executable.read_text()
    executable.write_text(original + "\nif '--help' not in sys.argv:\n print({!r},file=sys.stderr) if {!r} else None\n raise SystemExit({})\n".format(stderr, stderr, exit_code))
    armed = watch.arm(store, manager, THREAD, definition(watch, tools))
    record = finished(store, armed["id"])
    assert record["phase"] == phase
    assert record["queue_accepted"] is accepted
    assert record["wake_clean"] is wake


def test_command_bounds_output_timeout_and_cancellation(watch):
    with pytest.raises(ValueError, match=r"\S"):
        watch.command([sys.executable, "-c", "print('a'*100000)"])
    result = watch.command([sys.executable, "-c", "import time; time.sleep(5)"], timeout=0.1)
    assert result["stop"] == "timeout"
    result = watch.command([sys.executable, "-c", "import time; time.sleep(5)"], control=lambda: "cancelled")
    assert result["stop"] == "cancelled"


def test_queue_uncertainty_is_not_retried(watch, store, tools, manager, monkeypatch):
    calls = []
    original = watch.command

    def command(argv, **kwargs):
        if "queue" in argv and "--help" not in argv:
            calls.append(argv)
            return {"stdout": "", "stderr": "", "returncode": None, "stop": "timeout", "event": None}
        return original(argv, **kwargs)

    def start(record, _folder, _environment):
        store.update(record["id"], ready=True)

    monkeypatch.setattr(manager, "start", start)
    monkeypatch.setattr(watch, "command", command)
    monkeypatch.setattr(watch, "notify", lambda *_args, **_kwargs: None)
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "0.01s"))
    watch.worker(store, manager, armed["id"])
    assert len(calls) == 1
    assert store.run(armed["id"])["phase"] == "submission-uncertain"


def test_cancellation_during_delivery_filters_queued_prompt(watch, store, tools, manager, monkeypatch):
    original = watch.command
    prompts = []

    def command(argv, **kwargs):
        if "queue" in argv and "--help" not in argv:
            prompts.append(argv[argv.index("--message") + 1])
            store.cancel(THREAD)
            return {"stdout": "", "stderr": "", "returncode": 0, "stop": None, "event": None}
        return original(argv, **kwargs)

    monkeypatch.setattr(manager, "start", lambda record, _folder, _environment: store.update(record["id"], ready=True))
    monkeypatch.setattr(watch, "command", command)

    def unexpected_notify(*_args, **_kwargs):
        raise AssertionError("cancelled delivery should not notify")

    monkeypatch.setattr(watch, "notify", unexpected_notify)
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "0.01s"))
    watch.worker(store, manager, armed["id"])
    assert len(prompts) == 1
    receipt = json.loads(store.chat(THREAD)["receipt"])
    assert receipt["phase"] == "queued"
    assert receipt["queue_accepted"]
    assert watch.hook(store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": prompts[0]})["decision"] == "block"


def test_successor_receipt_cannot_be_overwritten(watch, store, tools, manager):
    first = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "10s"))
    second = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "10s"))
    store.update(first["id"], phase="cancelled", diagnostic="old worker")
    assert json.loads(store.chat(THREAD)["receipt"])["id"] == second["id"]
    assert "diagnostic" not in json.loads(store.chat(THREAD)["receipt"])
    store.cancel(THREAD)
    finished(store, first["id"])
    finished(store, second["id"])


def test_launch_failure_invalidates_generation_and_preserves_definition(watch, store, tools, manager, monkeypatch):
    def fail(_record, _folder, _environment):
        raise ValueError("synthetic manager failure")

    monkeypatch.setattr(manager, "start", fail)
    with pytest.raises(ValueError, match=r"\S"):
        watch.arm(store, manager, THREAD, definition(watch, tools))
    chat = store.chat(THREAD)
    assert not chat["valid"]
    assert chat["definition"]
    assert json.loads(chat["receipt"])["phase"] == "failed"
    watch.reconcile(store, manager)
    assert not list((store.root / "runs").iterdir())


def test_gc_does_not_stop_worker_between_queue_and_notification(watch, store, tools, manager):
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "10s"))
    store.update(armed["id"], phase="queued")
    assert watch.reconcile(store, manager)["interrupted"] == []
    assert manager.alive(store.run(armed["id"]))
    store.cancel(THREAD)
    finished(store, armed["id"])


def test_stream_pending_does_not_accumulate(watch):
    source = "import json\nfor i in range(5000): print(json.dumps({'ready':False}),flush=True)\nprint(json.dumps({'ready':True}),flush=True)"
    result = watch.command([sys.executable, "-c", source], stream=True)
    assert result["event"]["trigger"] == "condition"


def test_descendant_inheriting_pipes_does_not_block_reaping(watch):
    source = "import subprocess,sys\nsubprocess.Popen([sys.executable,'-c','import time; time.sleep(30)'])\nprint('done',flush=True)"
    started = time.monotonic()
    result = watch.command([sys.executable, "-c", source], timeout=2)
    assert result["returncode"] == 0
    assert time.monotonic() - started < 2


def test_gc_reports_interruption_without_queue_and_expires_state(watch, store, tools, manager):
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "10s"))
    process = manager.processes[armed["id"]]
    process.kill()
    process.communicate()
    manager.processes.pop(armed["id"])
    result = watch.reconcile(store, manager, now=time.time() + 16)
    assert result["interrupted"][0]["id"] == armed["id"]
    assert not tools[1].exists()
    assert json.loads(store.chat(THREAD)["receipt"])["phase"] == "interrupted"
    assert store.chat(THREAD)["definition"]
    watch.reconcile(store, manager, now=time.time() + watch.RETENTION + 20)
    assert store.chat(THREAD) is None


def test_gc_protects_active_definition_and_only_latest_receipt(watch, store, tools, manager):
    first = watch.arm(store, manager, THREAD, definition(watch, tools))
    finished(store, first["id"])
    second = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "10s"))
    watch.reconcile(store, manager, now=time.time() + watch.RETENTION + 20)
    assert store.chat(THREAD)["definition"]
    assert json.loads(store.chat(THREAD)["receipt"])["id"] == second["id"]
    assert store.run(first["id"]) is None
    store.cancel(THREAD)
    finished(store, second["id"])


def test_private_state_rejects_symlinks_and_public_permissions(watch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / "la-watch").mkdir(mode=0o755)
    with pytest.raises(ValueError, match=r"\S"):
        watch.Store(home)
    (home / "la-watch").chmod(0o700)
    root = home / "la-watch" / "watchers"
    root.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match=r"\S"):
        watch.Store(home)


def test_database_schema_rejected_without_overwrite(watch, store):
    store.db.execute("PRAGMA user_version=999")
    with pytest.raises(ValueError, match=r"\S"):
        watch.Store(store.home)
    assert store.db.execute("PRAGMA user_version").fetchone()[0] == 999


def test_gc_reclaims_database_pages(watch, store, manager):
    store.db.execute("UPDATE chats SET definition=?,used=0,hook_seen=0", (json.dumps({"source": "x" * 60000}),))
    peak = store.db.execute("PRAGMA page_count").fetchone()[0]
    watch.reconcile(store, manager)
    assert store.db.execute("PRAGMA auto_vacuum").fetchone()[0] == 1
    assert store.db.execute("PRAGMA page_count").fetchone()[0] < peak
    assert store.db.execute("PRAGMA freelist_count").fetchone()[0] == 0


@pytest.mark.parametrize(("role", "worker_command"), [("watch", "_worker"), ("condition", "_condition")])
def test_native_linux_and_mac_submission_are_one_shot(watch, store, monkeypatch, tmp_path, role, worker_command):
    calls = []
    folder = tmp_path / "snapshot $dollar ' \u00e9"
    folder.mkdir()
    script = folder / "worker.py"
    script.write_text("import json, sys\nprint(json.dumps(sys.argv))\n", encoding="utf-8")
    monkeypatch.setattr(watch, "checked", lambda args, **_kwargs: calls.append(args) or "")
    monkeypatch.setattr(watch.sys, "platform", "linux")
    native = watch.Native(store)
    generation = str(uuid.uuid4())
    record = {"id": generation, "service": native.service(generation), "domain": "", "role": role}
    native.start(record, folder, {"CODEX_HOME": str(store.home)})
    assert "--property=Restart=no" in calls[0]
    assert "--scope" not in calls[0]
    assert "--property=CollectMode=inactive-or-failed" in calls[0]
    linux_argv = calls[0][calls[0].index("--") + 1 :]
    monkeypatch.setattr(watch.sys, "platform", "darwin")
    native = watch.Native(store)
    record.update(service=native.service(generation), domain=native.domain)
    native.start(record, folder, {"CODEX_HOME": str(store.home)})
    assert calls[-1][:2] == ["launchctl", "bootstrap"]
    with (folder / "job.plist").open("rb") as source:
        job = plistlib.load(source)
    assert job["RunAtLoad"]
    assert not job["KeepAlive"]
    for argv in (linux_argv, job["ProgramArguments"]):
        stub_argv = json.loads(subprocess.check_output(argv, cwd=str(tmp_path), universal_newlines=True, timeout=5))
        assert stub_argv[:3] == [str(script), worker_command, "--home-b64"]
        assert base64.urlsafe_b64decode(stub_argv[3]).decode("utf-8") == str(store.home)
        assert stub_argv[4:] == ["--id", generation]


def test_notification_clear_is_bound_to_session_owner(watch, monkeypatch):
    calls = []
    monkeypatch.setattr(watch.sys, "platform", "linux")
    monkeypatch.setattr(watch, "notification_identity", lambda _budget=None: ["new-bus", ":1.new"])
    monkeypatch.setattr(watch, "checked", lambda args, **_kwargs: calls.append(args) or "")
    watch.notify({}, {"id": 12, "server": ["old-bus", ":1.old"]}, clear=True)
    assert not calls
    watch.notify({}, {"id": 12, "server": ["new-bus", ":1.new"]}, clear=True)
    assert calls[0][-1] == "12"


def test_notification_text_is_passed_as_data(watch, monkeypatch):
    calls = []
    monkeypatch.setattr(watch.sys, "platform", "darwin")
    monkeypatch.setattr(watch, "checked", lambda args, **_kwargs: calls.append(args) or "")
    watch.notify({"label": '"; do shell script "bad"', "trigger": "deadline", "phase": "queued", "thread": THREAD})
    assert calls[0][0] == "/usr/bin/osascript"
    assert "bad" not in calls[0][2]
    assert "bad" in calls[0][3]


@pytest.mark.skipif(not os.environ.get("LA_WATCH_NATIVE_TESTS"), reason="explicit native service-manager test")
@pytest.mark.parametrize("home_name", ["native home", "native $UNSET ${USER} \u00e9"])
def test_real_service_survives_launcher_and_never_restarts(watch, store, tools, monkeypatch, home_name):
    native_store = watch.Store(store.home / home_name)
    native_store.activate(THREAD)
    watch.hook(native_store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "Begin"})
    store = native_store
    monkeypatch.setenv("CODEX_HOME", str(store.home))
    args = [sys.executable, str(SCRIPT), "start", "--thread", THREAD, "--after", "0.5s", "--label", "Isolated native test", "--codex", str(tools[0])]
    launcher = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    assert launcher.returncode == 0, launcher.stdout
    armed = json.loads(launcher.stdout)
    record = finished(store, armed["id"])
    assert record["queue_accepted"]
    native = watch.Native(store)
    end = time.monotonic() + 5
    while native.alive(record) and time.monotonic() < end:
        time.sleep(0.05)
    assert not native.alive(record)
    watch.reconcile(store, native)
    assert store.run(armed["id"]) is None
    store.close()


def reserved(watch, store, tools, manager, monkeypatch, *arguments):
    """Reserve a runnable generation without starting another worker process."""
    monkeypatch.setattr(manager, "start", lambda record, _folder, _environment: store.update(record["id"], ready=True))
    return watch.arm(store, manager, THREAD, definition(watch, tools, *arguments))["id"]


def test_session_start_alone_cannot_establish_readiness(watch, store, tools, manager):
    store.db.execute("DELETE FROM chats")
    watch.hook(store, {"session_id": THREAD, "hook_event_name": "SessionStart", "source": "startup"})
    with pytest.raises(ValueError, match=r"\S"):
        watch.arm(store, manager, THREAD, definition(watch, tools))
    assert not manager.processes


@pytest.mark.parametrize("phase", ["queued", "submission-failed", "submission-uncertain"])
def test_invalidation_preserves_terminal_outcome_and_expiry(watch, store, tools, manager, monkeypatch, phase):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    store.update(generation, phase=phase, queue_accepted=phase == "queued", queue_diagnostic="diagnostic", spec=None, complete=True)
    finished_at = store.chat(THREAD)["finished"]
    watch.hook(store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "New direction"})
    receipt = json.loads(store.chat(THREAD)["receipt"])
    assert receipt["phase"] == phase
    assert receipt["invalidated"]
    assert receipt["queue_diagnostic"]
    assert store.chat(THREAD)["finished"] == finished_at
    assert not store.chat(THREAD)["valid"]


def test_late_delivery_result_is_retained_without_readmission(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    store.update(generation, phase="firing", triggered=time.time(), prompt="event")
    store.cancel(THREAD)
    store.update(generation, phase="queued", queue_accepted=True, complete=True, spec=None)
    receipt = json.loads(store.chat(THREAD)["receipt"])
    assert receipt["phase"] == "queued"
    assert receipt["queue_accepted"]
    assert not store.admit(THREAD, "event", generation)


@pytest.mark.parametrize("completed", [True, False])
def test_event_expiry_is_checked_without_maintenance(watch, store, tools, manager, monkeypatch, completed):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    prompt = watch.compact({"la_watch": 1, "id": generation})
    old = time.time() - watch.RETENTION - 1
    store.update(generation, phase="queued" if completed else "firing", prompt=prompt, triggered=old)
    if completed:
        store.db.execute("UPDATE chats SET finished=?", (old,))
    assert watch.hook(store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": prompt})["decision"] == "block"


def test_new_trigger_from_long_running_watch_is_not_expired(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    prompt = watch.compact({"la_watch": 1, "id": generation})
    record = store.run(generation)
    record["created"] = time.time() - watch.RETENTION - 100
    store.db.execute("UPDATE runs SET record=? WHERE id=?", (watch.compact(record), generation))
    store.update(generation, phase="firing", prompt=prompt, triggered=time.time())
    assert watch.hook(store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": prompt}) is None


def test_gc_preserves_completion_during_service_query(watch, store, tools, manager, monkeypatch):
    reserved(watch, store, tools, manager, monkeypatch)

    def finish(record, **_kwargs):
        store.update(record["id"], phase="queued", queue_accepted=True, complete=True, spec=None)
        return False

    monkeypatch.setattr(manager, "alive", finish)
    assert watch.reconcile(store, manager, now=time.time() + 16)["interrupted"] == []
    receipt = json.loads(store.chat(THREAD)["receipt"])
    assert receipt["phase"] == "queued"
    assert receipt["queue_accepted"]


@pytest.mark.parametrize("signum", [signal.SIGTERM, signal.SIGINT])
def test_external_signal_is_reported_as_interrupted_once(watch, store, tools, manager, signum):
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "1h"))
    process = manager.processes[armed["id"]]
    process.send_signal(signum)
    record = finished(store, armed["id"])
    process.communicate(timeout=3)
    assert process.returncode == 0
    assert record["phase"] == "interrupted"
    assert not tools[1].exists()
    result = watch.reconcile(store, manager)
    assert result["interrupted"][0]["id"] == armed["id"]
    assert watch.reconcile(store, manager)["interrupted"] == []


def test_condition_and_codex_paths_use_their_respective_bases(watch, tools, tmp_path, monkeypatch):
    launch = tmp_path / "launch"
    condition = tmp_path / "condition"
    launch.mkdir()
    condition.mkdir()
    for folder in (launch, condition):
        executable = folder / "probe"
        executable.write_text("#!/bin/sh\nexit 0\n")
        executable.chmod(0o700)
    monkeypatch.chdir(launch)
    spec = definition(watch, tools, "--cwd", str(condition), "--probe-argv", '["./probe"]', "--codex", "./probe")
    assert spec["condition"]["argv"][0] == str(condition / "probe")
    assert spec["codex"] == str(launch / "probe")
    reused = watch.build_spec(watch.parser().parse_args(["rearm", "--cwd", str(launch)]), spec)
    assert reused["condition"]["argv"] == spec["condition"]["argv"]
    monkeypatch.setenv("PATH", ".")
    assert watch.executable_path("probe", condition) == str(condition / "probe")


def test_delivery_survives_removed_condition_directory(watch, store, tools, manager, monkeypatch, tmp_path):
    folder = tmp_path / "ephemeral"
    folder.mkdir()
    generation = reserved(watch, store, tools, manager, monkeypatch, "--cwd", str(folder), "--after", "0.01s")
    folder.rmdir()
    monkeypatch.setattr(watch, "notify", lambda *_args, **_kwargs: None)
    watch.worker(store, manager, generation)
    assert store.run(generation)["queue_accepted"]
    assert tools[1].exists()


def test_stdout_closure_ends_stream_before_process_exit(watch):
    with pytest.raises(ValueError, match=r"\S"):
        watch.command([sys.executable, "-c", "import os,time;os.close(1);time.sleep(20)"], stream=True, timeout=1)


def test_stream_stderr_uses_a_rolling_tail(watch):
    source = "import sys\nsys.stderr.write('x'*200000+'tail');sys.stderr.flush()\nprint('{\"ready\":true}',flush=True)"
    result = watch.command([sys.executable, "-c", source], stream=True)
    assert result["event"]
    assert len(result["stderr"]) <= watch.RECORD_LIMIT
    assert result["stderr"].endswith("tail")


def test_stream_clock_shift_has_no_fixed_monotonic_lifetime(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch, "--after", "1s", "--stream-argv", watch.compact([sys.executable, "-c", "pass"]))
    original = watch.command
    now = time.time()
    timeouts = []

    def command(argv, **kwargs):
        if "queue" in argv:
            return {"stop": None, "returncode": 0, "stderr": ""}
        timeouts.append(kwargs["timeout"])
        with monkeypatch.context() as patch:
            patch.setattr(watch.time, "time", lambda: now - 3600)
            assert kwargs["control"]() is None
            patch.setattr(watch.time, "time", lambda: now + 3600)
            assert kwargs["control"]() == "deadline"
        return {"stop": "deadline"}

    monkeypatch.setattr(watch, "command", command)
    monkeypatch.setattr(watch, "notify", lambda *_args, **_kwargs: None)

    # Advance only the wall clock after the subscriber returns, so the worker takes its deadline branch.
    def move_clock(argv, **kwargs):
        result = command(argv, **kwargs)
        if "queue" not in argv:
            monkeypatch.setattr(watch.time, "time", lambda: now + 3600)
        return result

    monkeypatch.setattr(watch, "command", move_clock)
    watch.worker(store, manager, generation)
    assert timeouts == [None]
    assert store.run(generation)["trigger"] == "deadline"
    assert original is not watch.command


def test_idle_worker_checks_cancellation_at_five_second_intervals(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch, "--after", "1h")
    clock = [time.time()]
    checked_at = []
    original = watch.independently_current

    def current(*args):
        checked_at.append(clock[0])
        return original(*args)

    def sleep(seconds):
        assert 0 < seconds <= 5
        clock[0] += seconds
        store.cancel(THREAD)

    monkeypatch.setattr(watch, "independently_current", current)
    monkeypatch.setattr(watch.time, "time", lambda: clock[0])
    monkeypatch.setattr(watch.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(watch.time, "sleep", sleep)
    watch.worker(store, manager, generation)
    assert checked_at
    assert clock[0] - checked_at[0] == 5
    assert store.run(generation)["phase"] == "cancelled"


def test_pending_notification_clear_is_retried_with_a_shared_budget(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    reference = {"id": 4, "server": ["bus", ":1.1"]}
    store.notification_posted(generation, reference)

    def unavailable(*_args, **kwargs):
        assert kwargs["budget"].remaining(5) <= 1
        raise TimeoutError("synthetic budget exhaustion")

    monkeypatch.setattr(watch, "notify", unavailable)
    watch.cancel_watch(store, THREAD)
    assert not store.current(THREAD, generation)
    assert store.db.execute("SELECT COUNT(*) FROM notification_clears").fetchone()[0] == 1
    calls = []
    monkeypatch.setattr(watch, "notify", lambda *_args, **kwargs: calls.append(kwargs))
    watch.reconcile(store, manager)
    assert calls[0]["clear"]
    assert store.db.execute("SELECT COUNT(*) FROM notification_clears").fetchone()[0] == 0


def test_slow_services_do_not_starve_later_maintenance(watch, store, tools, manager, monkeypatch):
    generations = [reserved(watch, store, tools, manager, monkeypatch) for _ in range(3)]
    clock = [0.0]
    visited = []

    def alive(record, budget):
        visited.append(record["id"])
        clock[0] += budget.remaining(3)
        raise TimeoutError("slow service")

    monkeypatch.setattr(watch.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(manager, "alive", alive)
    for _index in range(3):
        watch.reconcile(store, manager, now=time.time() + 16, budget=watch.Budget(1))
    assert set(visited) == set(generations)
    assert clock[0] == 3


def test_notification_clear_budget_is_shared_across_calls(watch, monkeypatch):
    monkeypatch.setattr(watch.sys, "platform", "linux")
    clock = [0.0]
    timeouts = []

    def checked(argv, timeout):
        timeouts.append(timeout)
        clock[0] += 0.4
        if argv[-1].endswith("GetId"):
            return "('" + "a" * 32 + "',)"
        return "(':1.1',)"

    monkeypatch.setattr(watch.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(watch, "checked", checked)
    watch.notify({}, {"id": 4, "server": ["a" * 32, ":1.1"]}, clear=True, budget=watch.Budget(1))
    assert timeouts == pytest.approx([1, 0.6, 0.2])


def test_doctor_does_not_run_maintenance(watch, store, tools, manager, monkeypatch, capsys):
    monkeypatch.setenv("CODEX_HOME", str(store.home))
    monkeypatch.setattr(watch, "Native", lambda _store: manager)

    def unexpected(*_args, **_kwargs):
        raise AssertionError("diagnostics must not reconcile watches")

    monkeypatch.setattr(watch, "reconcile", unexpected)
    assert watch.main(["doctor", "--thread", THREAD, "--codex", str(tools[0])]) == 0
    assert json.loads(capsys.readouterr().out)["queue_supported"]


def test_signal_after_begin_rolls_back_before_interruption_handling(watch, store, monkeypatch):
    original = store.execute

    def execute(sql, parameters=()):
        value = original(sql, parameters)
        if sql == "BEGIN IMMEDIATE":
            raise watch.WorkerTerminated()
        return value

    monkeypatch.setattr(store, "execute", execute)
    with pytest.raises(watch.WorkerTerminated), store.transaction():
        raise AssertionError("signal should occur before transaction body")
    assert not store.db.in_transaction
    monkeypatch.setattr(store, "execute", original)
    with store.transaction():
        assert store.chat(THREAD)


def test_existing_schema_open_does_not_need_a_write_lock(watch, store):
    store.db.execute("BEGIN IMMEDIATE")
    try:
        another = watch.Store(store.home, budget=watch.Budget(0.2))
        another.close()
    finally:
        store.db.execute("ROLLBACK")


def test_blank_protocol_lines_remain_errors(watch):
    with pytest.raises(ValueError, match=r"\S"):
        watch.command([sys.executable, "-c", "print('',flush=True)"], stream=True)


def test_unrelated_run_entries_do_not_generate_cleanup_errors(watch, store, manager):
    stray = store.root / "runs" / ".DS_Store"
    stray.write_bytes(b"not a Watch payload")
    stray.touch()
    future = time.time() + 30
    assert not watch.reconcile(store, manager, now=future)["diagnostics"]
    assert stray.exists()


def test_unused_recently_visited_chats_do_not_repeat_expiry_work(watch, store):
    store.db.execute("UPDATE chats SET used=?,hook_seen=?", (time.time() - watch.RETENTION - 1, time.time()))
    assert "c:" + THREAD not in store.maintenance_keys(time.time())


def test_unsupported_host_hooks_are_quiet_without_opening_state(watch, monkeypatch, capsys):
    monkeypatch.setattr(watch.sys, "platform", "win32")
    monkeypatch.setattr(watch.sys, "stdin", io.StringIO(watch.compact({"session_id": THREAD, "hook_event_name": "SessionStart"})))
    assert watch.main(["hook"]) == 0
    assert capsys.readouterr().out == ""


def test_notification_reference_survives_successive_replacements(watch, store, tools, manager, monkeypatch):
    first = reserved(watch, store, tools, manager, monkeypatch)
    reference = {"id": 42, "server": ["bus", ":1.1"]}
    store.notification_posted(first, reference)
    reserved(watch, store, tools, manager, monkeypatch)
    third = reserved(watch, store, tools, manager, monkeypatch)
    assert store.run(third)["previous_notification"] == reference
    calls = []
    monkeypatch.setattr(watch, "notify", lambda *_args, **_kwargs: calls.append(1))
    watch.cancel_watch(store, THREAD)
    watch.cancel_watch(store, THREAD)
    assert calls == [1]
    assert "previous_notification" not in json.loads(store.chat(THREAD)["receipt"])


def test_collected_successful_run_still_acknowledges_startup(watch, store, tools, manager, monkeypatch):
    def start(record, _folder, _environment):
        store.update(record["id"], phase="queued", ready=True, complete=True, queue_accepted=True, spec=None)
        watch.remove_payload(store, record["id"])
        store.forget_run(record["id"])

    monkeypatch.setattr(manager, "start", start)
    armed = watch.arm(store, manager, THREAD, definition(watch, tools))
    assert armed["phase"] == "queued"
    assert store.run(armed["id"]) is None


def test_failed_old_start_cannot_cancel_its_successor(watch, store, tools, manager, monkeypatch):
    generations = []

    def start(record, _folder, _environment):
        generations.append(record["id"])
        monkeypatch.setattr(manager, "start", lambda current, *_args: store.update(current["id"], ready=True))
        generations.append(watch.arm(store, manager, THREAD, definition(watch, tools))["id"])
        raise ValueError("old start failed after replacement")

    monkeypatch.setattr(manager, "start", start)
    with pytest.raises(ValueError, match=r"\S"):
        watch.arm(store, manager, THREAD, definition(watch, tools))
    assert store.current(THREAD, generations[1])
    assert store.run(generations[0])["phase"] == "failed"


def test_replacement_does_not_inherit_a_notification_closed_during_preparation(watch, store, tools, manager, monkeypatch):
    first = reserved(watch, store, tools, manager, monkeypatch)
    reference = {"id": 42, "server": ["bus", ":1.1"]}
    store.notification_posted(first, reference)
    store.defer_clear(THREAD, first, reference)

    def queue_supported(_executable):
        store.forget_clear(THREAD, first, watch.compact(reference), closed=True)
        return True

    monkeypatch.setattr(watch, "queue_supported", queue_supported)
    second = reserved(watch, store, tools, manager, monkeypatch)
    assert "previous_notification" not in store.run(second)


def test_post_notification_refreshes_ownership_after_acquiring_the_lock(watch, store, tools, manager, monkeypatch):
    first = reserved(watch, store, tools, manager, monkeypatch)
    reference = {"id": 42, "server": ["bus", ":1.1"]}
    store.notification_posted(first, reference)
    second = reserved(watch, store, tools, manager, monkeypatch)
    stale = store.run(second)
    assert stale["previous_notification"] == reference
    store.defer_clear(THREAD, first, reference)

    @watch.contextlib.contextmanager
    def notification_lock(_store, _budget):
        store.forget_clear(THREAD, first, watch.compact(reference), closed=True)
        yield

    calls = []
    monkeypatch.setattr(watch, "notification_lock", notification_lock)
    monkeypatch.setattr(watch, "notify", lambda _record, previous, **_kwargs: calls.append(previous))
    watch.post_notification(store, stale)
    assert calls == [None]


def test_failed_native_removal_preserves_ownership_for_retry(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    store.update(generation, phase="queued", complete=True, spec=None)

    def fail(_record, **_kwargs):
        raise ValueError("synthetic native failure")

    monkeypatch.setattr(manager, "remove", fail)
    assert watch.reconcile(store, manager)["diagnostics"]
    assert store.run(generation)
    assert (store.root / "runs" / generation).exists()


def test_native_remove_reports_unconfirmed_failure(watch, store, monkeypatch):
    monkeypatch.setattr(watch.sys, "platform", "darwin")
    native = watch.Native(store)
    generation = str(uuid.uuid4())
    record = {"id": generation, "service": native.service(generation), "backend": "launchd", "domain": native.domain}
    monkeypatch.setattr(watch, "checked", lambda *_args, **_kwargs: "")
    monkeypatch.setattr(watch, "command", lambda *_args, **_kwargs: {"returncode": 5, "stop": None, "stdout": "", "stderr": "failure"})
    with pytest.raises(ValueError, match=r"\S"):
        native.remove(record)


def test_probe_protocol_rejects_malformed_utf8(watch, store, tools, manager):
    source = 'import sys;sys.stdout.buffer.write(b\'{"ready":true,"summary":"\\xff"}\')'
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "10s", "--probe-argv", json.dumps([sys.executable, "-c", source])))
    assert finished(store, armed["id"])["trigger"] == "monitoring-error"


def test_failed_stream_retains_its_stderr(watch, store, tools, manager):
    source = "import sys;sys.stderr.write('subscription denied');sys.stderr.flush();raise SystemExit(4)"
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "10s", "--stream-argv", json.dumps([sys.executable, "-c", source])))
    record = finished(store, armed["id"])
    assert record["trigger"] == "monitoring-error"
    assert "subscription denied" in record["diagnostic"]


def test_notification_uses_scalar_unicode_for_gvariant(watch, monkeypatch):
    calls = []
    monkeypatch.setattr(watch.sys, "platform", "linux")
    monkeypatch.setattr(watch, "notification_identity", lambda *_args: ["bus", ":1.1"])
    monkeypatch.setattr(watch, "checked", lambda args, **_kwargs: calls.append(args) or "(uint32 4,)")
    watch.notify({"label": "Launch \U0001f680", "trigger": "deadline", "phase": "queued", "thread": THREAD})
    title = calls[0][calls[0].index("org.freedesktop.Notifications.Notify") + 4]
    assert "\U0001f680" in title
    assert "\\ud83d" not in title


def test_locked_database_prompt_still_invalidates_generation(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch, "--after", "1h")
    lock = sqlite3.connect(str(store.root / "state.sqlite"), isolation_level=None)
    lock.execute("BEGIN IMMEDIATE")
    try:
        payload = watch.compact({"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "Stop the old task"})
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "hook"], env=dict(os.environ, CODEX_HOME=str(store.home)), input=payload.encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=7, check=False
        )
        assert result.returncode == 0
        assert json.loads(result.stdout)["systemMessage"]
    finally:
        lock.execute("ROLLBACK")
        lock.close()
    assert not store.current(THREAD, generation)
    prompt = watch.compact({"la_watch": 1, "id": generation})
    store.update(generation, phase="firing", prompt=prompt, triggered=time.time())
    assert not store.admit(THREAD, prompt, generation)
    assert not store.status(THREAD)["valid"]


def test_marker_failure_blocks_prompt_when_watch_state_exists(watch, store, monkeypatch, capsys):
    monkeypatch.setenv("CODEX_HOME", str(store.home))
    monkeypatch.setattr(watch.sys, "stdin", io.StringIO(watch.compact({"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "New direction"})))

    def fail(*_args, **_kwargs):
        raise PermissionError("synthetic marker failure")

    monkeypatch.setattr(watch.Invalidations, "advance", fail)
    assert watch.main(["hook"]) == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "block"


def test_explicit_cancellation_can_be_rearmed_without_another_prompt(watch, store, tools, manager, monkeypatch):
    first = reserved(watch, store, tools, manager, monkeypatch)
    store.cancel(THREAD)
    second = watch.arm(store, manager, THREAD, definition(watch, tools))
    assert second["id"] != first
    assert store.current(THREAD, second["id"])


def test_epoch_expiry_does_not_remove_a_new_prompt(watch, store):
    old = store.epochs.read(THREAD)
    watch.hook(store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "New activity"})
    store.expire_chat(THREAD, time.time() + watch.RETENTION - 1)
    assert store.epochs.read(THREAD)["token"] != old["token"]


def test_orphan_epochs_and_interrupted_atomic_writes_are_reaped(watch, store, manager):
    other = "22222222-2222-4222-8222-222222222222"
    store.activate(other)
    abandoned = store.epochs.root / (".pending-" + other)
    abandoned.write_text("partial")
    abandoned.chmod(0o600)
    watch.reconcile(store, manager, now=time.time() + watch.RETENTION + 30)
    assert store.epochs.read(other) is None
    assert not abandoned.exists()


def test_command_guard_cleans_condition_after_controller_sigkill(tmp_path):
    pid_file = tmp_path / "condition.pid"
    condition = "import os,pathlib,time;pathlib.Path({!r}).write_text(str(os.getpid()));time.sleep(60)".format(str(pid_file))
    controller = "import importlib.util,sys\ns=importlib.util.spec_from_file_location('watch',{!r});m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m.command([sys.executable,'-c',{!r}],timeout=60)".format(
        str(SCRIPT), condition
    )
    process = subprocess.Popen([sys.executable, "-c", controller], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        end = time.monotonic() + 5
        while not pid_file.exists() and time.monotonic() < end:
            time.sleep(0.02)
        assert pid_file.exists()
        child = int(pid_file.read_text())
        process.kill()
        process.communicate(timeout=5)
        end = time.monotonic() + 3
        while time.monotonic() < end:
            status = subprocess.run(["ps", "-o", "stat=", "-p", str(child)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False).stdout.strip()
            if not status or status.startswith(b"Z"):
                break
            time.sleep(0.05)
        else:
            raise AssertionError("condition survived its controller")
    finally:
        if process.poll() is None:
            process.kill()
        process.communicate(timeout=5)


def test_native_owned_condition_result_is_consumed_and_cleaned(watch, store, tools, manager, monkeypatch):
    manager.backend = "launchd"
    manager.domain = "user/{}".format(os.getuid())
    owner = reserved(watch, store, tools, manager, monkeypatch, "--after", "1h")
    parent = store.run(owner)
    manager.backend = "launchd"
    original = watch.atomic_json

    def atomic_json(path, value):
        if path.name == "result.json":
            record = store.run(path.parent.name)
            assert record["phase"] == "condition-finished"
            assert record["complete"]
        original(path, value)

    monkeypatch.setattr(watch, "atomic_json", atomic_json)

    def start(record, _folder, _environment):
        watch.condition_worker(store, manager, record["id"])

    monkeypatch.setattr(manager, "start", start)
    monkeypatch.setattr(manager, "alive", lambda record, **_kwargs: record["id"] == owner)
    value = watch.supervised_condition(store, manager, parent, [sys.executable, "-c", "print('{\"ready\":true}',flush=True)"], 2, str(store.home), True, lambda: None)
    assert value["event"]["trigger"] == "condition"
    assert [row[0] for row in store.db.execute("SELECT id FROM runs")] == [owner]


def test_condition_cleanup_is_attempted_when_result_acknowledgement_fails(watch, store, tools, manager, monkeypatch):
    manager.backend = "launchd"
    manager.domain = "user/{}".format(os.getuid())
    owner = reserved(watch, store, tools, manager, monkeypatch, "--after", "1h")
    parent = store.run(owner)
    manager.backend = "launchd"
    removals = []
    monkeypatch.setattr(manager, "start", lambda _record, folder, _env: watch.atomic_json(folder / "result.json", {"stop": "cancelled"}))
    monkeypatch.setattr(manager, "alive", lambda record, **_kwargs: record["id"] == owner)
    monkeypatch.setattr(manager, "remove", lambda record, **_kwargs: removals.append(record["id"]))

    def consume_condition(_generation):
        raise sqlite3.OperationalError("synthetic acknowledgement failure")

    monkeypatch.setattr(store, "consume_condition", consume_condition)
    result = watch.supervised_condition(store, manager, parent, [sys.executable, "-c", "pass"], 2, str(store.home), True, lambda: None)
    assert result["stop"] == "cancelled"
    assert len(removals) == 1
    assert not store.run(removals[0])


def test_condition_supervisor_detects_lost_watcher(watch, store, tools, manager, monkeypatch):
    manager.backend = "launchd"
    manager.domain = "user/{}".format(os.getuid())
    owner = reserved(watch, store, tools, manager, monkeypatch, "--after", "1h")
    parent = store.run(owner)
    manager.backend = "launchd"
    monkeypatch.setattr(manager, "alive", lambda *_args, **_kwargs: False)
    monkeypatch.setattr(manager, "start", lambda record, _folder, _environment: watch.condition_worker(store, manager, record["id"]))
    result = watch.supervised_condition(store, manager, parent, [sys.executable, "-c", "import time;time.sleep(60)"], None, str(store.home), True, lambda: None)
    assert result["stop"] == "cancelled"


@pytest.mark.parametrize("manager_available", [True, False])
def test_missing_launchd_job_requires_a_responsive_manager(watch, store, monkeypatch, manager_available):
    monkeypatch.setattr(watch.sys, "platform", "darwin")
    native = watch.Native(store)
    generation = str(uuid.uuid4())
    record = {"id": generation, "service": native.service(generation), "backend": "launchd", "domain": native.domain}

    def command(argv, **_kwargs):
        code = (0 if manager_available else 5) if "print-disabled" in argv else 113
        return {"returncode": code, "stdout": "", "stderr": "unavailable" if code else "", "stop": None}

    monkeypatch.setattr(watch, "command", command)
    if manager_available:
        native.remove(record)
    else:
        with pytest.raises(ValueError, match=r"\S"):
            native.remove(record)


@pytest.mark.skipif(not os.environ.get("LA_WATCH_NATIVE_TESTS"), reason="explicit native condition supervision")
@pytest.mark.parametrize("database_locked", [False, True])
def test_native_condition_stops_after_watcher_sigkill(watch, store, tools, database_locked):
    native = watch.Native(store)
    native.available()
    armed = watch.arm(store, native, THREAD, definition(watch, tools, "--after", "1h"))
    owner = store.run(armed["id"])
    pid_file = store.root / "condition-test.pid"
    source = "import os,pathlib,time;pathlib.Path({!r}).write_text(str(os.getpid()));time.sleep(60)".format(str(pid_file))
    results = {}

    def coordinate():
        state = watch.Store(store.home)
        try:
            results["value"] = watch.supervised_condition(state, watch.Native(state), owner, [sys.executable, "-c", source], None, str(store.home), True, lambda: None)
        except BaseException as exc:
            results["error"] = repr(exc)
        finally:
            state.close()

    coordinator = threading.Thread(target=coordinate, daemon=True)
    lock = None
    coordinator.start()
    try:
        end = time.monotonic() + 10
        while not pid_file.exists() and time.monotonic() < end:
            time.sleep(0.05)
        assert pid_file.exists(), results
        if database_locked:
            lock = sqlite3.connect(str(store.root / "state.sqlite"), isolation_level=None)
            lock.execute("BEGIN EXCLUSIVE")
        if native.backend == "systemd":
            subprocess.run(["systemctl", "--user", "kill", "--signal=KILL", owner["service"]], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        else:
            subprocess.run(["launchctl", "kill", "SIGKILL", owner["domain"] + "/" + owner["service"]], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        coordinator.join(timeout=15)
        assert not coordinator.is_alive()
        assert "error" not in results, results
        assert results["value"]["stop"] == "cancelled"
        child = int(pid_file.read_text())
        status = subprocess.run(["ps", "-o", "stat=", "-p", str(child)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False).stdout.strip()
        assert not status or status.startswith(b"Z")
    finally:
        if lock is not None:
            lock.execute("ROLLBACK")
            lock.close()
        store.cancel(THREAD)
        native.remove(owner)
        coordinator.join(timeout=10)
        watch.reconcile(store, native)


def wait_path(path, timeout=5):
    """Wait for a subprocess's durable checkpoint without touching its database."""
    end = time.monotonic() + timeout
    while time.monotonic() < end and not path.exists():
        time.sleep(0.02)
    assert path.exists()


@pytest.mark.parametrize("copied", [False, True])
def test_executable_entry_point_handles_help_without_creating_state(tmp_path, copied):
    script = SCRIPT
    if copied:
        folder = tmp_path / "plugin ' space \u03a9"
        folder.mkdir()
        script = folder / "watch.py"
        shutil.copy2(str(SCRIPT), str(script))
    home = tmp_path / "unused home"
    result = subprocess.run([str(script), "--help"], cwd=str(tmp_path), env=dict(os.environ, CODEX_HOME=str(home)), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=False)
    assert result.returncode == 0
    assert b"--thread" in result.stdout
    assert b"--after" in result.stdout
    assert not result.stderr
    assert not home.exists()


def test_unenrolled_hooks_do_not_create_or_modify_state(watch, tmp_path, monkeypatch, capsys):
    home = tmp_path / "unused home"
    monkeypatch.setenv("CODEX_HOME", str(home))
    for event in ("SessionStart", "UserPromptSubmit"):
        monkeypatch.setattr(watch.sys, "stdin", io.StringIO(watch.compact({"session_id": THREAD, "hook_event_name": event, "prompt": "Ordinary question"})))
        assert watch.main(["hook"]) == 0
        assert capsys.readouterr().out == ""
        assert not home.exists()


def test_activation_requires_a_real_prompt_and_is_repeat_safe(watch, tmp_path):
    state = watch.Store(tmp_path / "home")
    try:
        assert state.activate(THREAD)["needs_prompt"]
        assert state.activate(THREAD)["needs_prompt"]
        assert not state.ready(THREAD)
        watch.hook(state, {"session_id": THREAD, "hook_event_name": "SessionStart"})
        assert not state.ready(THREAD)
        watch.hook(state, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "Continue"})
        marker = state.epochs.read(THREAD)
        assert not state.activate(THREAD)["needs_prompt"]
        assert state.epochs.read(THREAD) == marker
    finally:
        state.close()


def test_repeated_activation_preserves_a_live_generation(watch, store, tools, manager):
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "1h"))
    marker = store.epochs.read(THREAD)
    record = store.run(armed["id"])
    assert store.activate(THREAD)["hook_ready"]
    assert store.epochs.read(THREAD) == marker
    assert store.run(armed["id"]) == record
    store.cancel(THREAD)
    finished(store, armed["id"])


def test_clear_preserves_enrollment_but_deactivation_stops_it(watch, store, tools, manager, monkeypatch, capsys):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    watch.cancel_watch(store, THREAD, clear=True)
    assert store.ready(THREAD)
    store.deactivate(THREAD)
    assert store.epochs.read(THREAD) is None
    assert not store.chat(THREAD)["definition"]
    assert not store.current(THREAD, generation)
    before = (store.root / "state.sqlite").stat().st_mtime_ns
    monkeypatch.setenv("CODEX_HOME", str(store.home))
    monkeypatch.setattr(watch.sys, "stdin", io.StringIO(watch.compact({"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "Different task"})))
    assert watch.main(["hook"]) == 0
    assert capsys.readouterr().out == ""
    assert (store.root / "state.sqlite").stat().st_mtime_ns == before
    assert store.activate(THREAD)["needs_prompt"]


def test_expired_enrollment_does_not_refresh_itself_on_an_ordinary_prompt(watch, store):
    old = time.time() - watch.RETENTION - 1
    store.db.execute("UPDATE chats SET used=?,hook_seen=?", (old, old))
    assert watch.hook(store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "Returned after a month"}) is None
    assert store.epochs.read(THREAD) is None
    assert store.chat(THREAD) is None
    assert store.activate(THREAD)["needs_prompt"]


@pytest.mark.parametrize("value", [True, 1.0, False, "1", None])
def test_noninteger_event_markers_are_ordinary_prompts(watch, store, tools, manager, monkeypatch, value):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    assert watch.hook(store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": watch.compact({"la_watch": value})}) is None
    assert not store.current(THREAD, generation)


def test_deep_ordinary_json_still_invalidates_pending_delivery(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    prompt = watch.compact({"la_watch": 1, "id": generation})
    store.update(generation, phase="queued", complete=True, spec=None, prompt=prompt)
    payload = watch.compact({"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "[" * 1200 + "0" + "]" * 1200})
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "hook"], env=dict(os.environ, CODEX_HOME=str(store.home)), input=payload.encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False
    )
    assert result.returncode == 0
    assert not result.stderr
    assert not store.current(THREAD, generation)
    assert not store.admit(THREAD, prompt, generation)


@pytest.mark.parametrize("mode", ["probe", "stream"])
def test_deep_condition_json_reports_monitoring_error(watch, store, tools, manager, mode):
    raw = '{"ready":true,"summary":' + "[" * 1200 + "0" + "]" * 1200 + "}"
    source = "print({!r},flush=True)".format(raw)
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "10s", "--" + mode + "-argv", json.dumps([sys.executable, "-c", source])))
    record = finished(store, armed["id"])
    assert record["trigger"] == "monitoring-error"
    assert record["queue_accepted"]


def test_noisy_descendant_cannot_hide_a_failed_subscriber(watch, store, tools, manager):
    child = "import os\nwhile True: os.write(2,b'x'*4096)"
    source = "import subprocess,sys;subprocess.Popen([sys.executable,'-c',{!r}]);print('{{\"ready\":false}}',flush=True);raise SystemExit(4)".format(child)
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "2s", "--stream-argv", json.dumps([sys.executable, "-c", source])))
    assert finished(store, armed["id"])["trigger"] == "monitoring-error"


def test_marker_only_cancellation_recovers_notification_cleanup(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    store.update(generation, phase="queued", complete=True, spec=None)
    store.notification_posted(generation, {"id": 42, "server": ["bus", ":1.1"]})
    # Complete cleanup first, so only the durable receipt remains when the prompt transaction fails.
    watch.reconcile(store, manager)
    assert store.run(generation) is None
    store.epochs.advance(THREAD, prompt=True)
    calls = []
    monkeypatch.setattr(watch, "notify", lambda *_args, **kwargs: calls.append(kwargs))
    watch.reconcile(store, manager, now=time.time() + 6, budget=watch.Budget(1))
    assert calls
    assert calls[0]["clear"]
    assert not json.loads(store.chat(THREAD)["receipt"]).get("notification")


@contextlib.contextmanager
def trigger_with_locked_database(watch, store, tools, manager, tmp_path):
    """Release the worker's condition only after acquiring the database lock."""
    release = tmp_path / "release-trigger"
    source = "import pathlib, sys, time\nrelease = pathlib.Path(sys.argv[1])\nwhile not release.exists():\n    time.sleep(0.02)\nprint('{\"ready\":true}', flush=True)\n"
    argv = json.dumps([sys.executable, "-c", source, str(release)])
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "1h", "--stream-argv", argv))
    generation = armed["id"]
    folder = store.root / "runs" / generation
    with contextlib.closing(sqlite3.connect(str(store.root / "state.sqlite"), isolation_level=None)) as lock:
        lock.execute("BEGIN EXCLUSIVE")
        release.touch()
        trigger = folder / "trigger.json"
        wait_path(trigger)
        assert json.loads(trigger.read_text())["trigger_kind"] == "condition"
        yield generation, folder


def test_trigger_waits_for_sqlite_recovery_without_restarting(watch, store, tools, manager, tmp_path):
    with trigger_with_locked_database(watch, store, tools, manager, tmp_path) as (generation, folder):
        process = manager.processes[generation]
        with pytest.raises(subprocess.TimeoutExpired):
            process.wait(timeout=0.5)
        assert not (folder / "delivery.json").exists()
        assert not tools[1].exists()
    assert finished(store, generation)["phase"] == "queued"
    assert process.wait(timeout=8) == 0
    assert tools[1].exists()


def test_cancellation_remains_effective_during_sqlite_recovery(watch, store, tools, manager, tmp_path):
    with trigger_with_locked_database(watch, store, tools, manager, tmp_path) as (generation, folder):
        store.epochs.advance(THREAD, prompt=True)
        process = manager.processes[generation]
        process.communicate(timeout=4)
        assert process.returncode == 0
        assert not tools[1].exists()
        assert (folder / "trigger.json").exists()
    watch.reconcile(store, manager)
    assert not tools[1].exists()
    assert json.loads(store.chat(THREAD)["receipt"])["phase"] == "cancelled"
    assert not folder.exists()


def test_delivery_outcome_recovers_without_a_second_submission(watch, store, tools, manager, tmp_path):
    submitted = tmp_path / "submitted"
    release = tmp_path / "release"
    tools[0].write_text(
        "#!{}\nimport pathlib,sys,time\nif '--help' in sys.argv:\n print('--thread --message --resume')\nelse:\n p=pathlib.Path({!r});p.write_text(p.read_text()+'1' if p.exists() else '1')\n while not pathlib.Path({!r}).exists():time.sleep(.02)\n".format(
            sys.executable, str(submitted), str(release)
        )
    )
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "0.01s"))
    wait_path(submitted)
    lock = sqlite3.connect(str(store.root / "state.sqlite"), isolation_level=None)
    lock.execute("BEGIN EXCLUSIVE")
    try:
        release.touch()
        journal = store.root / "runs" / armed["id"] / "delivery.json"
        end = time.monotonic() + 5
        while time.monotonic() < end and json.loads(journal.read_text())["phase"] != "queued":
            time.sleep(0.02)
        assert json.loads(journal.read_text())["phase"] == "queued"
        assert submitted.read_text() == "1"
    finally:
        lock.execute("ROLLBACK")
        lock.close()
    assert finished(store, armed["id"])["queue_accepted"]
    assert submitted.read_text() == "1"


def test_permanent_storage_failure_retains_evidence_and_attempts_an_alert(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    original = store.execute

    def execute(sql, parameters=()):
        if sql.startswith("UPDATE"):
            raise sqlite3.OperationalError("attempt to write a readonly database")
        return original(sql, parameters)

    alerts = []
    monkeypatch.setattr(store, "execute", execute)
    monkeypatch.setattr(watch, "notify", lambda record, **_kwargs: alerts.append(record))
    with pytest.raises(sqlite3.OperationalError, match=r"\S"):
        watch.worker(store, manager, generation)
    journal = store.root / "runs" / generation / "failure.json"
    assert json.loads(journal.read_text())["phase"] == "failed"
    assert len(alerts) == 1
    assert not tools[1].exists()
    monkeypatch.setattr(store, "execute", original)
    watch.reconcile(store, manager)
    assert not journal.exists()
    assert json.loads(store.chat(THREAD)["receipt"])["phase"] == "failed"


def test_maintenance_discovers_only_indexed_batches(watch, store, manager, monkeypatch):
    def forbidden(_path):
        raise AssertionError("maintenance must not scan directories")

    monkeypatch.setattr(pathlib.Path, "iterdir", forbidden)
    for index in range(1000):
        store.schedule("c:" + str(uuid.uuid4()), index)
    assert len(store.maintenance_keys(time.time())) == 32
    watch.reconcile(store, manager, budget=watch.Budget(0.01))


def test_condition_jobs_inherit_the_owners_launchd_domain(watch, store, tools, manager, monkeypatch):
    manager.backend = "launchd"
    manager.domain = "user/{}".format(os.getuid())
    generation = reserved(watch, store, tools, manager, monkeypatch, "--after", "1h")
    owner = dict(store.run(generation), domain="user/{}".format(os.getuid()))
    manager.backend = "launchd"
    manager.domain = "gui/{}".format(os.getuid())
    domains = []

    def start(record, _folder, _environment):
        domains.append(record["domain"])
        watch.condition_worker(store, manager, record["id"])

    monkeypatch.setattr(manager, "start", start)
    monkeypatch.setattr(manager, "alive", lambda record, **_kwargs: record["id"] == generation)
    result = watch.supervised_condition(store, manager, owner, [sys.executable, "-c", "print('{\"ready\":true}',flush=True)"], 2, str(store.home), True, lambda: None)
    assert result["event"]
    assert domains == [owner["domain"]]


def test_fake_worker_does_not_enter_real_launchd_on_macos(watch, store, tools, manager):
    manager.platform = "darwin"
    armed = watch.arm(store, manager, THREAD, definition(watch, tools, "--after", "10s", "--probe-argv", json.dumps([sys.executable, "-c", "print('{\"ready\":true}')"])))
    assert finished(store, armed["id"])["trigger"] == "condition"


@pytest.mark.parametrize("field", ["id", "thread", "epoch", "domain", "service", "backend", "role", "created", "deadline"])
def test_execution_identity_cannot_be_mutated(watch, store, tools, manager, monkeypatch, field):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    with pytest.raises(ValueError, match=r"\S"):
        store.update(generation, **{field: "replacement"})


@pytest.mark.parametrize(("event", "seconds"), [("UserPromptSubmit", 4), ("SessionStart", 8)])
def test_hook_budget_includes_marker_and_database_preparation(watch, store, monkeypatch, capsys, event, seconds):
    clock = [0.0]
    deadlines = []
    original_store = watch.Store
    original_advance = watch.Invalidations.advance

    def advance(self, thread, **kwargs):
        deadlines.append(kwargs["budget"].end)
        clock[0] += 0.8
        return original_advance(self, thread, **kwargs)

    def create(home, budget=None):
        assert budget is not None
        deadlines.append(budget.end)
        clock[0] += 0.5
        return original_store(home, budget=budget)

    monkeypatch.setattr(watch.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(watch.Invalidations, "advance", advance)
    monkeypatch.setattr(watch, "Store", create)
    monkeypatch.setenv("CODEX_HOME", str(store.home))
    monkeypatch.setattr(watch.sys, "stdin", io.StringIO(watch.compact({"session_id": THREAD, "hook_event_name": event, "prompt": "Continue"})))
    assert watch.main(["hook"]) == 0
    assert capsys.readouterr().out == ""
    assert deadlines
    assert set(deadlines) == {seconds}


def test_hook_commands_expand_the_plugin_root_safely(watch, tmp_path):
    plugin = tmp_path / "plugin ' space \u03a9"
    scripts = plugin / "skills" / "watch" / "scripts"
    scripts.mkdir(parents=True)
    shutil.copyfile(str(SCRIPT), str(scripts / "watch.py"))
    payload = json.loads((SCRIPT.parents[3] / "hooks" / "hooks.json").read_text())
    home = tmp_path / "unused home"
    for event in ("UserPromptSubmit", "SessionStart"):
        hook = payload["hooks"][event][0]["hooks"][0]
        environment = dict(os.environ, PLUGIN_ROOT=str(plugin), CODEX_HOME=str(home))
        result = subprocess.run(
            ["/bin/sh", "-c", hook["command"]],
            env=environment,
            input=watch.compact({"session_id": THREAD, "hook_event_name": event, "prompt": "Continue"}).encode(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=hook["timeout"],
            check=False,
        )
        assert result.returncode == 0
        assert not result.stdout
        assert not result.stderr
        assert not home.exists()


def test_doctor_does_not_create_state_or_enroll_a_chat(watch, tmp_path, tools, manager, monkeypatch, capsys):
    home = tmp_path / "unused home"
    monkeypatch.setenv("CODEX_HOME", str(home))
    monkeypatch.setattr(watch, "Native", lambda _store: manager)
    assert watch.main(["doctor", "--thread", THREAD, "--codex", str(tools[0])]) == 0
    result = json.loads(capsys.readouterr().out)
    assert not result["activated"]
    assert not result["hook_ready"]
    assert result["readiness"]["next_action"] == "start"
    assert result["readiness"]["code"] == "not-activated"
    assert not home.exists()


@pytest.mark.parametrize("action", ["activate", "status", "doctor"])
def test_cli_readiness_reports_the_appropriate_setup_step(watch, store, tools, manager, monkeypatch, capsys, action):
    monkeypatch.setenv("CODEX_HOME", str(store.home))
    monkeypatch.setattr(watch, "Native", lambda _store: manager)
    monkeypatch.setattr(watch, "hook_inventory", lambda *_args, **_kwargs: {"state": "needs-review"})
    monkeypatch.setattr(watch, "inspect_session", lambda *_args, **_kwargs: watch.SessionInspection({"state": "needs-review"}))
    assert watch.main([action, "--thread", THREAD, "--codex", str(tools[0])]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["hook_ready"]
    assert result["readiness"]["next_action"] == "review-hooks"
    assert result["readiness"]["activated"]


@pytest.mark.parametrize(
    ("state", "action"),
    [("trusted", "send-prompt"), ("unknown", "send-prompt"), ("needs-review", "review-hooks"), ("disabled", "enable-hooks"), ("missing", "inspect-hooks"), ("changed", "resume-chat")],
)
def test_blocked_first_start_enrolls_without_launching(watch, tmp_path, tools, monkeypatch, capsys, state, action):
    home = tmp_path / "never activated"
    monkeypatch.setenv("CODEX_HOME", str(home))
    monkeypatch.setattr(watch, "Native", lambda _store: types.SimpleNamespace(available=lambda: None))
    monkeypatch.setattr(watch, "inspect_session", lambda *_args, **_kwargs: watch.SessionInspection({"state": state}))
    assert watch.main(["start", "--thread", THREAD, "--codex", str(tools[0]), "--after", "30s", "--label", "First watch"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["error"]
    assert result["readiness"]["activated"] is True
    assert result["readiness"]["next_action"] == action
    with contextlib.closing(watch.Store(home, readonly=True)) as state_store:
        assert state_store.epochs.read(THREAD) is not None
        assert state_store.chat(THREAD) is not None
        assert not state_store.execute("SELECT id FROM runs").fetchall()
    assert not tools[1].exists()


@pytest.mark.parametrize("initial", ["fresh", "deactivated", "rearm"])
def test_cli_arms_from_the_first_prompt_without_explicit_activation(watch, tmp_path, tools, monkeypatch, capsys, initial):
    home = tmp_path / "first use"
    monkeypatch.setenv("CODEX_HOME", str(home))
    monkeypatch.setenv("CODEX_THREAD_ID", THREAD)
    turn = str(uuid.uuid4())
    calls = []

    def inspect(_home, thread, executable=None, need_turn=False):
        calls.append((thread, executable, need_turn))
        return watch.SessionInspection({"state": "trusted"}, turn)

    monkeypatch.setattr(watch, "inspect_session", inspect)
    with contextlib.closing(watch.Store(home)) as state:
        if initial != "fresh":
            state.activate(THREAD)
            state.deactivate(THREAD)
        if initial == "rearm":
            state.execute("UPDATE chats SET definition=? WHERE thread=?", (watch.compact(definition(watch, tools)), THREAD))
        manager = ProcessManager(watch, state)
        monkeypatch.setattr(watch, "Native", lambda _store: manager)
        payload = {"session_id": THREAD, "turn_id": turn, "hook_event_name": "UserPromptSubmit", "prompt": "Start the approved watch"}
        monkeypatch.setattr(watch.sys, "stdin", io.StringIO(json.dumps(payload)))
        assert watch.main(["hook"]) == 0
        assert capsys.readouterr().out == ""
        try:
            argv = ["rearm"] if initial == "rearm" else ["start", "--after", "0.3s", "--label", "First watch"]
            assert watch.main([*argv, "--codex", str(tools[0])]) == 0
            result = json.loads(capsys.readouterr().out)
            assert state.ready(THREAD)
            assert watch.Bootstrap(home).candidate(THREAD) is None
            assert calls == [(THREAD, str(tools[0]), True)]
            assert finished(state, result["id"])["queue_accepted"]
        finally:
            manager.close()


@pytest.mark.parametrize("initial", ["fresh", "expired", "marker-only"])
def test_prompt_after_a_blocked_first_start_completes_readiness(watch, tmp_path, tools, monkeypatch, capsys, initial):
    home = tmp_path / "fallback"
    monkeypatch.setenv("CODEX_HOME", str(home))
    with contextlib.closing(watch.Store(home)) as state:
        if initial == "expired":
            state.activate(THREAD)
            state.execute("UPDATE chats SET used=0,hook_seen=0 WHERE thread=?", (THREAD,))
        elif initial == "marker-only":
            original = watch.atomic_json

            def failed_publication(path, value, **kwargs):
                original(path, value, **kwargs)
                if path.name == THREAD:
                    raise OSError("test failure after marker publication")

            with monkeypatch.context() as patch:
                patch.setattr(watch, "atomic_json", failed_publication)
                with pytest.raises(OSError, match=r"\S"):
                    state.activate(THREAD)
            assert state.epochs.read(THREAD) is not None
            assert state.chat(THREAD) is None
        manager = ProcessManager(watch, state)
        monkeypatch.setattr(watch, "Native", lambda _store: manager)
        argv = ["start", "--thread", THREAD, "--codex", str(tools[0]), "--after", "0.3s", "--label", "Fallback watch"]
        try:
            assert watch.main(argv) == 1
            result = json.loads(capsys.readouterr().out)
            assert result["readiness"]["next_action"] == "send-prompt"
            assert result["readiness"]["activated"]
            assert state.chat(THREAD) is not None
            assert not manager.processes
            marker = state.epochs.read(THREAD)
            watch.hook(state, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "Continue"})

            def forbidden(*_args, **_kwargs):
                raise AssertionError("an enrolled chat must not repeat activation")

            monkeypatch.setattr(watch, "activate_chat", forbidden)
            assert watch.main(argv) == 0
            result = json.loads(capsys.readouterr().out)
            assert state.epochs.read(THREAD)["token"] != marker["token"]
            assert finished(state, result["id"])["queue_accepted"]
        finally:
            manager.close()


@pytest.mark.parametrize(
    "arguments", [["start"], ["start", "--after", "0s", "--label", "Invalid"], ["start", "--after", "1h", "--label", "Invalid", "--probe-python", "/missing/condition.py"], ["rearm"]]
)
def test_invalid_first_arm_never_enrolls(watch, tmp_path, tools, monkeypatch, capsys, arguments):
    home = tmp_path / "invalid first arm"
    monkeypatch.setenv("CODEX_HOME", str(home))
    assert watch.main([*arguments, "--thread", THREAD, "--codex", str(tools[0])]) == 1
    assert json.loads(capsys.readouterr().out)["error"]
    with contextlib.closing(watch.Store(home, readonly=True)) as state:
        assert state.epochs.read(THREAD) is None
        assert state.chat(THREAD) is None
        assert not state.execute("SELECT id FROM runs").fetchall()
    assert not tools[1].exists()


@pytest.mark.parametrize("stage", ["inspection", "handoff", "reservation"])
@pytest.mark.parametrize("event", ["prompt", "deactivate"])
def test_first_arm_rejects_an_intervening_epoch_change(watch, tmp_path, tools, monkeypatch, stage, event):
    home = tmp_path / "racing first arm"
    turn = str(uuid.uuid4())
    watch.Bootstrap(home).record(THREAD, turn)
    with contextlib.closing(watch.Store(home)) as state:
        manager = ProcessManager(watch, state)

        def intervene():
            if event == "deactivate":
                state.deactivate(THREAD)
            else:
                watch.hook(state, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "New direction"})

        def inspect(*_args, **_kwargs):
            if stage == "inspection":
                intervene()
            return watch.SessionInspection({"state": "trusted"}, turn)

        monkeypatch.setattr(watch, "inspect_session", inspect)
        original = watch.activate_chat

        def activate(*args, **kwargs):
            result = original(*args, **kwargs)
            if stage == "handoff":
                intervene()
            return result

        monkeypatch.setattr(watch, "activate_chat", activate)
        if stage == "reservation":
            original_service = manager.service

            def service(generation):
                intervene()
                return original_service(generation)

            monkeypatch.setattr(manager, "service", service)
        with pytest.raises(ValueError, match=r"\S"):
            watch.arm(state, manager, THREAD, definition(watch, tools))
        assert not manager.processes
        assert not state.execute("SELECT id FROM runs").fetchall()
        assert not tools[1].exists()


@pytest.mark.parametrize("failure", ["backend", "queue-options", "queue-command"])
def test_unusable_runtime_does_not_enroll_or_consume_first_use_evidence(watch, tmp_path, tools, monkeypatch, failure):
    home = tmp_path / "unusable runtime"
    cache = watch.Bootstrap(home)
    cache.record(THREAD, str(uuid.uuid4()))
    receipt = cache.candidate(THREAD)

    def unavailable(*_args, **_kwargs):
        raise ValueError("test unavailable runtime")

    monkeypatch.setattr(watch, "inspect_session", unavailable)
    with contextlib.closing(watch.Store(home)) as state:
        manager = ProcessManager(watch, state)
        if failure == "backend":
            monkeypatch.setattr(manager, "available", unavailable)
        else:
            monkeypatch.setattr(watch, "queue_supported", unavailable if failure == "queue-command" else lambda _executable: False)
        with pytest.raises(ValueError, match=r"\S"):
            watch.arm(state, manager, THREAD, definition(watch, tools))
        assert state.chat(THREAD) is None
        assert state.epochs.read(THREAD) is None
        assert cache.candidate(THREAD) == receipt
        assert not manager.processes
        assert not tools[1].exists()


def test_refused_start_reports_readiness_and_preserves_a_live_watch(watch, store, tools, manager, monkeypatch, capsys):
    generation = reserved(watch, store, tools, manager, monkeypatch, "--after", "1h")
    monkeypatch.setattr(watch, "hook_inventory", lambda *_args: {"state": "disabled"})
    monkeypatch.setenv("CODEX_HOME", str(store.home))
    monkeypatch.setattr(watch, "Native", lambda _store: manager)
    assert watch.main(["start", "--thread", THREAD, "--codex", str(tools[0]), "--after", "30s", "--label", "Refused replacement"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["error"]
    assert result["readiness"]["next_action"] == "enable-hooks"
    assert store.current(THREAD, generation)


def test_a_durable_condition_result_precedes_a_later_deadline(watch, store, tools, manager, monkeypatch):
    manager.backend = "launchd"
    manager.domain = "user/{}".format(os.getuid())
    generation = reserved(watch, store, tools, manager, monkeypatch, "--after", "1h")
    owner = store.run(generation)
    clock = [time.time()]
    original = watch.atomic_json

    def atomic_json(path, value):
        original(path, value)
        if path.name == "condition.json":
            clock[0] = owner["deadline"] + 1

    monkeypatch.setattr(watch.time, "time", lambda: clock[0])
    monkeypatch.setattr(watch, "atomic_json", atomic_json)
    monkeypatch.setattr(manager, "alive", lambda record, **_kwargs: record["id"] == generation)
    monkeypatch.setattr(manager, "start", lambda record, *_args: watch.condition_worker(store, manager, record["id"]))
    result = watch.supervised_condition(
        store, manager, owner, [sys.executable, "-c", "print('{\"ready\":true}',flush=True)"], 2, str(store.home), True, lambda: "deadline" if clock[0] > owner["deadline"] else None
    )
    assert result["event"]["trigger"] == "condition"
    assert result["observed_at"] < owner["deadline"]


def test_recovered_delivery_overrides_cancellation_with_its_original_timestamp(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    store.cancel(THREAD)
    timestamp = time.time() - 60
    record = store.delivered(generation, {"phase": "queued", "queue_accepted": True, "wake_clean": True, "finished": timestamp})
    assert record["phase"] == "queued"
    assert store.chat(THREAD)["finished"] == timestamp
    assert not store.current(THREAD, generation)
    record = store.delivered(generation, {"phase": "submission-uncertain", "queue_accepted": False, "finished": time.time()})
    assert record["phase"] == "queued"
    assert record["queue_accepted"]
    assert store.chat(THREAD)["finished"] == timestamp


def test_stale_notification_copies_cannot_reopen_acknowledged_cleanup(watch, store, tools, manager, monkeypatch):
    first = reserved(watch, store, tools, manager, monkeypatch)
    reference = {"id": 42, "server": ["bus", ":1.1"], "lease": str(uuid.uuid4())}
    store.notification_posted(first, reference)
    reserved(watch, store, tools, manager, monkeypatch)
    third = reserved(watch, store, tools, manager, monkeypatch)
    calls = []
    monkeypatch.setattr(watch, "notify", lambda *_args, **kwargs: calls.append(kwargs))
    watch.cancel_watch(store, THREAD)
    assert store.notification_closed(reference)
    assert store.run(first)["notification"] == reference
    watch.reconcile(store, manager, now=time.time() + 16)
    watch.cancel_watch(store, THREAD)
    assert len(calls) == 1
    assert not store.run(first)
    assert not store.run(third)
    assert store.notification_closed(reference)
    watch.reconcile(store, manager, now=time.time() + watch.RETENTION + 30)
    assert not store.notification_closed(reference)


def test_cleared_notification_ids_can_be_owned_again_with_a_new_lease(watch, store, tools, manager, monkeypatch):
    first = reserved(watch, store, tools, manager, monkeypatch)
    old = {"id": 42, "server": ["bus", ":1.1"], "lease": str(uuid.uuid4())}
    store.notification_posted(first, old)
    calls = []
    monkeypatch.setattr(watch, "notify", lambda *_args, **kwargs: calls.append(kwargs))
    watch.cancel_watch(store, THREAD)
    second = reserved(watch, store, tools, manager, monkeypatch)
    current = dict(old, lease=str(uuid.uuid4()))
    store.notification_posted(second, current)
    watch.cancel_watch(store, THREAD)
    assert len(calls) == 2
    assert store.notification_closed(old)
    assert store.notification_closed(current)


def test_failed_start_invalidates_only_its_marker_and_retains_unconfirmed_payload(watch, store, tools, manager, monkeypatch):
    records = []

    def start(record, *_args):
        records.append(record)
        raise ValueError("submission failed after launch")

    def remove(_record, **_kwargs):
        raise ValueError("manager unavailable")

    monkeypatch.setattr(manager, "start", start)
    monkeypatch.setattr(manager, "remove", remove)
    with pytest.raises(ValueError, match=r"\S"):
        watch.arm(store, manager, THREAD, definition(watch, tools))
    record = records[0]
    assert not watch.independently_current(store, record)
    assert (store.root / "runs" / record["id"]).exists()
    assert store.run(record["id"])


def test_invalidation_of_an_old_generation_preserves_a_successor(watch, store, tools, manager, monkeypatch):
    first = reserved(watch, store, tools, manager, monkeypatch)
    second = reserved(watch, store, tools, manager, monkeypatch)
    marker = store.epochs.read(THREAD)
    store.epochs.invalidate(THREAD, first)
    assert store.epochs.read(THREAD) == marker
    assert store.current(THREAD, second)


def test_marker_access_error_blocks_a_prompt_before_database_access(watch, store, tools, manager, monkeypatch, capsys):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    original = pathlib.Path.lstat
    marker = store.epochs.root / THREAD

    def lstat(path):
        if path == marker:
            raise PermissionError("marker directory is unreadable")
        return original(path)

    monkeypatch.setenv("CODEX_HOME", str(store.home))
    monkeypatch.setattr(pathlib.Path, "lstat", lstat)
    monkeypatch.setattr(watch.sys, "stdin", io.StringIO(watch.compact({"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "New direction"})))
    assert watch.main(["hook"]) == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "block"
    monkeypatch.setattr(pathlib.Path, "lstat", original)
    assert store.current(THREAD, generation)
    watch.hook(store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "New direction"})
    assert not store.current(THREAD, generation)


def test_replacement_acknowledges_the_old_notification_lease(watch, store, tools, manager, monkeypatch):
    first = reserved(watch, store, tools, manager, monkeypatch)
    original = {"id": 42, "server": ["bus", ":1.1"], "lease": "old"}
    store.notification_posted(first, original)
    second = reserved(watch, store, tools, manager, monkeypatch)
    replacement = dict(original, lease="new")
    clears = []

    def notify(_record, previous=None, clear=False, **_kwargs):
        if clear:
            clears.append(previous)
            return None
        assert previous == original
        return replacement

    monkeypatch.setattr(watch, "notify", notify)
    watch.post_notification(store, store.run(second))
    assert store.notification_closed(original)
    assert "previous_notification" not in store.run(second)
    watch.cancel_watch(store, THREAD)
    watch.cancel_watch(store, THREAD)
    assert clears == [replacement]


def test_fatal_alert_ownership_survives_database_failure(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    original = store.execute
    reference = {"id": 42, "server": ["bus", ":1.1"], "lease": "failure"}
    alerts = []

    def execute(sql, parameters=()):
        if sql.startswith("UPDATE"):
            raise sqlite3.OperationalError("readonly database")
        return original(sql, parameters)

    def notify(_record, _previous=None, clear=False, **kwargs):
        alerts.append(dict(kwargs, clear=clear))
        return None if clear else reference

    monkeypatch.setattr(store, "execute", execute)
    monkeypatch.setattr(watch, "notify", notify)
    with pytest.raises(sqlite3.OperationalError, match=r"\S"):
        watch.worker(store, manager, generation)
    journal = store.root / "runs" / generation / "notification.json"
    assert json.loads(journal.read_text()) == reference
    monkeypatch.setattr(store, "execute", original)
    watch.reconcile(store, manager)
    assert json.loads(store.chat(THREAD)["receipt"])["notification"] == reference
    watch.cancel_watch(store, THREAD)
    assert len(alerts) == 2
    assert alerts[-1]["clear"]


def test_fatal_alert_is_transient_when_journaling_is_unavailable(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch)

    def write(*_args, **_kwargs):
        raise PermissionError("journal unavailable")

    alerts = []
    with monkeypatch.context() as patch:
        patch.setattr(watch, "atomic_json", write)
        patch.setattr(watch, "notify", lambda _record, **kwargs: alerts.append(kwargs))
        watch.report_failure(store, store.run(generation), ValueError("failure"))
    assert len(alerts) == 1
    assert alerts[0]["persistent"] is False


def test_fatal_alert_does_not_notify_for_a_replaced_generation(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    record = store.run(generation)
    reserved(watch, store, tools, manager, monkeypatch)
    alerts = []
    monkeypatch.setattr(watch, "notify", lambda *_args, **_kwargs: alerts.append(1))
    watch.report_failure(store, record, ValueError("late failure"))
    assert not alerts


def test_transient_linux_fallback_requests_expiration(watch, monkeypatch):
    calls = []
    monkeypatch.setattr(watch.sys, "platform", "linux")
    monkeypatch.setattr(watch, "notification_identity", lambda *_args: ["bus", ":1.1"])
    monkeypatch.setattr(watch, "checked", lambda argv, **_kwargs: calls.append(argv) or "(uint32 42,)")
    watch.notify({"label": "Failure", "thread": THREAD, "trigger": "monitoring-error", "phase": "failed"}, persistent=False)
    assert int(calls[0][-1]) > 0
    assert "resident" not in calls[0][-2]


def test_activation_readiness_is_sampled_once(store, monkeypatch):
    calls = []
    monkeypatch.setattr(store, "ready", lambda _thread: calls.append(1) or len(calls) == 1)
    result = store.activate(THREAD)
    assert len(calls) == 1
    assert result["hook_ready"]
    assert not result["needs_prompt"]


def test_revision_does_not_repeat_source_io(watch, monkeypatch):
    expected = watch.revision()

    def read(_path):
        raise AssertionError("revision should be cached")

    monkeypatch.setattr(pathlib.Path, "read_bytes", read)
    assert watch.revision() == expected


def test_busy_timeout_is_only_reset_when_its_value_changes(watch, store, monkeypatch):
    statements = []
    monkeypatch.setattr(watch.time, "monotonic", lambda: 0.0)
    store.db.set_trace_callback(statements.append)
    for _index in range(10):
        store.execute("SELECT 1")
    assert sum(value.startswith("PRAGMA busy_timeout=") for value in statements) <= 1
    with watch.limited_store(store, watch.Budget(0.1)):
        store.execute("SELECT 1")
        assert store.db.execute("PRAGMA busy_timeout").fetchone()[0] <= 100


def test_reopening_current_schema_preserves_existing_data(watch, store):
    before = store.chat(THREAD)
    with contextlib.closing(watch.Store(store.home)) as other:
        assert other.chat(THREAD) == before
        assert other.db.execute("SELECT value FROM maintenance WHERE key='schema_revision'").fetchone()[0] == str(watch.SCHEMA_REVISION)
        assert other.db.execute("PRAGMA user_version").fetchone()[0] == 1
        assert "c:" + THREAD in other.maintenance_keys(time.time() + watch.RETENTION + 1)


def test_failed_schema_initialization_leaves_no_partial_schema(watch, tmp_path, monkeypatch):
    home = tmp_path / "codex home"
    connect = sqlite3.connect

    def fail_setup(*args, **kwargs):
        db = connect(*args, **kwargs)
        db.set_authorizer(lambda action, name, *_args: sqlite3.SQLITE_DENY if action == sqlite3.SQLITE_CREATE_TABLE and name == "closed_notifications" else sqlite3.SQLITE_OK)
        return db

    with monkeypatch.context() as patch:
        patch.setattr(sqlite3, "connect", fail_setup)
        with pytest.raises(sqlite3.DatabaseError):
            watch.Store(home)

    with contextlib.closing(connect(watch.state_path(home) / "state.sqlite")) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 0
        assert not db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    with contextlib.closing(watch.Store(home)) as store:
        assert store.db.execute("PRAGMA user_version").fetchone()[0] == 1


def test_future_schema_revision_is_rejected_without_overwrite(watch, store):
    store.db.execute("UPDATE maintenance SET value='999' WHERE key='schema_revision'")
    with pytest.raises(ValueError, match=r"\S"):
        watch.Store(store.home)
    assert store.db.execute("SELECT value FROM maintenance WHERE key='schema_revision'").fetchone()[0] == "999"


@pytest.mark.parametrize("readonly", [True, False])
def test_missing_schema_revision_is_rejected_without_overwrite(watch, store, readonly):
    store.db.execute("DELETE FROM maintenance WHERE key='schema_revision'")
    with pytest.raises(ValueError, match=r"\S"):
        watch.Store(store.home, readonly=readonly)
    assert store.db.execute("SELECT value FROM maintenance WHERE key='schema_revision'").fetchone() is None


@pytest.mark.parametrize("code", [0, 1, 7])
def test_guardian_observes_fast_child_exit_without_waiting_for_fallback(watch, code):
    start = time.monotonic()
    result = watch.command([sys.executable, "-c", "raise SystemExit({})".format(code)], timeout=2)
    assert result["returncode"] == code
    assert not result["stop"]
    assert time.monotonic() - start < 2


def test_a_submission_claim_commits_one_attempt_despite_later_cancellation(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch, "--after", "0.01s")
    original = watch.atomic_json
    cancelled = []

    def write(path, value):
        original(path, value)
        if path.name == "delivery.json" and not cancelled:
            cancelled.append(True)
            store.cancel(THREAD)

    monkeypatch.setattr(watch, "atomic_json", write)
    watch.worker(store, manager, generation)
    assert tools[1].exists()
    record = store.run(generation)
    assert record["phase"] == "queued"
    assert record["queue_accepted"]
    assert not store.admit(THREAD, record["prompt"], generation)


def test_cancellation_is_persisted_before_restoring_trigger_metadata(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch, "--after", "0.01s")
    original = store.triggered

    def triggered(identity, event):
        value = original(identity, event)
        store.epochs.invalidate(THREAD, identity)
        return value

    monkeypatch.setattr(store, "triggered", triggered)
    watch.worker(store, manager, generation)
    record = store.run(generation)
    assert record["phase"] == "cancelled"
    assert not tools[1].exists()


def test_named_transitions_reject_out_of_order_operations(watch, store, tools, manager, monkeypatch):
    generation = reserved(watch, store, tools, manager, monkeypatch)
    with pytest.raises(ValueError, match=r"\S"):
        store.triggered(generation, {"trigger": "condition"})
    with pytest.raises(ValueError, match=r"\S"):
        store.delivered(generation, {"phase": "queued", "queue_accepted": True})
    store.waiting(generation)
    store.triggered(generation, {"trigger": "condition"})
    with pytest.raises(ValueError, match=r"\S"):
        store.waiting(generation)


def test_notification_cleanup_imports_a_replacement_waiting_for_sql_recovery(watch, store, tools, manager, monkeypatch):
    first = reserved(watch, store, tools, manager, monkeypatch)
    old = {"id": 42, "server": ["bus", ":1.1"], "lease": "old"}
    store.notification_posted(first, old)
    second = reserved(watch, store, tools, manager, monkeypatch)
    new = dict(old, lease="new")
    watch.atomic_json(store.root / "runs" / second / "notification.json", new)
    clears = []
    monkeypatch.setattr(watch, "notify", lambda _record, previous=None, **_kwargs: clears.append(previous))
    watch.cancel_watch(store, THREAD)
    watch.cancel_watch(store, THREAD)
    assert clears == [new]
    assert store.notification_closed(old)
    assert store.notification_closed(new)


@pytest.mark.parametrize(
    ("event", "reason"),
    [
        ({"trigger": "deadline", "trigger_kind": "deadline"}, "The wait deadline was reached."),
        ({"trigger": "build-ready", "summary": "The CI build passed."}, "Condition met: The CI build passed."),
        ({"trigger": "CI_build.ready"}, "Condition met: CI build ready."),
        ({"trigger": "condition"}, "The watched condition was met."),
        ({"trigger": "monitoring-error", "trigger_kind": "monitoring-error", "summary": "Custom condition failed"}, "Monitoring the condition failed."),
    ],
)
@pytest.mark.parametrize(
    ("delivery", "status"),
    [
        ({"phase": "queued", "queue_accepted": True, "wake_clean": True}, "Codex was asked to resume working."),
        ({"phase": "queued", "queue_accepted": True, "wake_clean": False}, "Chat message queued. Open the chat to check whether Codex resumed working."),
        ({"phase": "submission-failed", "queue_accepted": False}, "Chat message could not be sent. Open the chat to check."),
        ({"phase": "submission-uncertain", "queue_accepted": False}, "Chat message delivery could not be confirmed. Open the chat to check."),
    ],
)
def test_notification_trigger_and_delivery_matrix(watch, event, reason, delivery, status):
    record = dict(event, **delivery, label="Build monitoring", thread=THREAD, diagnostic="private diagnostic", queue_diagnostic="private queue diagnostic")
    original = dict(record)
    title, body = watch.notification_text(record)
    assert title == "Codex Watch: Build monitoring"
    assert body.splitlines() == [reason, status, "Open chat: codex resume " + THREAD]
    assert record == original


@pytest.mark.parametrize(
    "delivery",
    [
        {"phase": "waiting"},
        {"phase": "firing"},
        {"phase": "failed"},
        {"phase": "submission-failed"},
        {"phase": "submission-uncertain"},
        {"phase": "queued", "queue_accepted": True, "wake_clean": True},
        {"phase": "queued", "queue_accepted": True, "wake_clean": False},
    ],
)
def test_fatal_notification_preserves_delivery_evidence(watch, delivery):
    record = dict(delivery, label="Build monitoring", thread=THREAD, trigger="deadline", error="private failure diagnostic")
    original = dict(record)
    title, body = watch.notification_text(record, failure=True)
    assert title == "Codex Watch: Build monitoring"
    lines = body.splitlines()
    assert lines[0] == "Something went wrong. Open the chat to check what happened."
    assert lines[-1] == "Open chat: codex resume " + THREAD
    if delivery["phase"] in ("waiting", "firing", "failed"):
        assert len(lines) == 2
    else:
        assert lines[1] == watch.notification_text(record)[1].splitlines()[1]
    assert "private failure diagnostic" not in body
    assert record == original


def test_notification_text_preserves_supplied_spelling_and_bounds(watch):
    record = {"thread": THREAD, "label": "eBay: CI cache", "trigger": "opaque-event-name", "summary": "rsync preserved /mnt/CaseSensitive!", "phase": "queued", "wake_clean": True}
    title, body = watch.notification_text(record)
    assert title.endswith(record["label"])
    assert body.splitlines()[0] == "Condition met: " + record["summary"]
    assert record["trigger"] not in body
    record.update(label="x" * 500, summary="y" * 500)
    title, body = watch.notification_text(record)
    assert title == "Codex Watch: " + "x" * 80
    assert body.splitlines()[0] == "Condition met: " + "y" * 160 + "."
    assert body.splitlines()[-1].endswith(THREAD)


def test_notification_text_handles_missing_optional_metadata(watch):
    title, body = watch.notification_text({"thread": THREAD})
    assert title == "Codex Watch: Background wait"
    assert body.splitlines()[0] == "The watched condition was met."
    assert "could not be confirmed" in body
    _, body = watch.notification_text({"thread": THREAD, "phase": "queued"})
    assert "Chat message queued." in body
    assert "was asked to resume" not in body


@pytest.mark.parametrize("persistent", [True, False])
@pytest.mark.parametrize("failure", [True, False])
def test_native_notification_adapters_share_safe_content(watch, monkeypatch, persistent, failure):
    record = {"label": "eBay <CI> \U0001f680", "summary": "Artifact <ready> & verified", "trigger": "custom", "phase": "queued", "queue_accepted": True, "wake_clean": True, "thread": THREAD}
    calls = []
    monkeypatch.setattr(watch, "notification_identity", lambda *_args: ["bus", ":1.1"])
    monkeypatch.setattr(watch, "checked", lambda argv, **_kwargs: calls.append(argv) or "(uint32 42,)")
    monkeypatch.setattr(watch.sys, "platform", "linux")
    watch.notify(record, persistent=persistent, failure=failure)
    linux = calls.pop()
    title, body = watch.notification_text(record, failure=failure)
    assert json.loads(linux[linux.index("org.freedesktop.Notifications.Notify") + 4]) == title
    assert json.loads(linux[linux.index("org.freedesktop.Notifications.Notify") + 5]) == watch.html.escape(body, quote=False)
    assert linux[-1] == ("0" if persistent else "10000")
    monkeypatch.setattr(watch.sys, "platform", "darwin")
    watch.notify(record, persistent=persistent, failure=failure)
    mac = calls.pop()
    assert mac[-2:] == [title, body]
    assert record["summary"] not in mac[2]


@pytest.mark.parametrize("outcome", ["queued", "submission-failed", "submission-uncertain"])
@pytest.mark.parametrize("failed_publication", ["journal", "database"])
def test_fatal_alert_keeps_delivery_result_when_publication_fails(watch, store, tools, manager, monkeypatch, outcome, failed_publication):
    generation = reserved(watch, store, tools, manager, monkeypatch, "--after", "0.01s")
    original_command = watch.command
    original_write = watch.atomic_json
    queued = []
    alerts = []

    def command(argv, **kwargs):
        if "queue" in argv:
            queued.append(argv)
            return {"stdout": "", "stderr": "", "returncode": 0 if outcome == "queued" else 2, "stop": "timeout" if outcome == "submission-uncertain" else None}
        return original_command(argv, **kwargs)

    def write(path, value):
        if failed_publication == "journal" and path.name == "delivery.json" and "queue_stop" in value:
            raise PermissionError("delivery journal unavailable")
        return original_write(path, value)

    def delivered(*_args):
        raise sqlite3.OperationalError("readonly database")

    monkeypatch.setattr(watch, "command", command)
    monkeypatch.setattr(watch, "atomic_json", write)
    if failed_publication == "database":
        monkeypatch.setattr(store, "delivered", delivered)
    monkeypatch.setattr(watch, "notify", lambda record, **kwargs: alerts.append((dict(record), kwargs)))
    with pytest.raises((PermissionError, sqlite3.OperationalError)):
        watch.worker(store, manager, generation)
    assert len(queued) == 1
    assert len(alerts) == 1
    record, options = alerts[0]
    assert options["failure"]
    assert record["phase"] == outcome
    assert record["queue_accepted"] == (outcome == "queued")
    assert watch.notification_text(record, failure=True)[1].splitlines()[1] == watch.notification_text(record)[1].splitlines()[1]


@pytest.mark.parametrize("trigger", ["deadline", "monitoring-error"])
@pytest.mark.parametrize("summary", ["", "The remote checkpoint was reached."])
def test_custom_event_names_do_not_imply_builtin_trigger_origin(watch, trigger, summary):
    event = watch.event_record(json.dumps({"ready": True, "trigger": trigger, "summary": summary}).encode())
    record = dict(event, thread=THREAD, phase="queued", wake_clean=True)
    reason = watch.notification_text(record)[1].splitlines()[0]
    assert reason.startswith("Condition met: ")
    if summary:
        assert reason == "Condition met: " + summary


@pytest.mark.parametrize("mode", ["probe", "stream"])
@pytest.mark.parametrize("trigger", ["deadline", "monitoring-error"])
def test_worker_records_custom_trigger_origin_without_changing_chat_event(watch, store, tools, manager, mode, trigger):
    event = {"ready": True, "trigger": trigger, "summary": "The remote checkpoint was reached."}
    source = "import json; print(json.dumps({!r}),flush=True)".format(event)
    spec = definition(watch, tools, "--after", "5s", "--" + mode + "-argv", json.dumps([sys.executable, "-c", source]))
    armed = watch.arm(store, manager, THREAD, spec)
    record = finished(store, armed["id"])
    assert record["trigger_kind"] == "condition"
    assert record["trigger"] == trigger
    assert record["triggered"] < record["deadline"]
    assert watch.notification_text(record)[1].splitlines()[0] == "Condition met: " + event["summary"]
    message = json.loads(record["prompt"])
    assert set(message) == {"la_watch", "id", "topic", "trigger", "summary"}
    assert message["trigger"] == trigger


@pytest.mark.parametrize(
    ("summary", "expected"),
    [
        ('"Deployment finished."', '"Deployment finished."'),
        ("\u201cDeployment finished!\u201d", "\u201cDeployment finished!\u201d"),
        ("'Deployment finished?'", "'Deployment finished?'"),
        ("Deployment finished (success.)", "Deployment finished (success.)"),
        ('"Deployment finished"', '"Deployment finished".'),
        ("Deployment finished (success)", "Deployment finished (success)."),
    ],
)
def test_notification_sentence_punctuation_handles_closing_delimiters(watch, summary, expected):
    event = watch.event_record(json.dumps({"ready": True, "summary": summary}).encode())
    _, body = watch.notification_text(dict(event, thread=THREAD))
    assert body.splitlines()[0] == "Condition met: " + expected
