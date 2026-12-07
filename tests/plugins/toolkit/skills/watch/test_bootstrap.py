"""First-prompt execution evidence, bounded storage, and activation handoff races."""

import contextlib
import importlib.util
import io
import json
import os
import pathlib
import sqlite3
import stat
import sys
import time
import types
import uuid

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[5] / "plugins/toolkit/skills/watch/scripts/watch.py"
THREAD = "11111111-1111-4111-8111-111111111111"
TURN = "22222222-2222-4222-8222-222222222222"


@pytest.fixture
def watch():
    spec = importlib.util.spec_from_file_location("watch_bootstrap_test", str(SCRIPT))
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def home(tmp_path, monkeypatch):
    path = tmp_path / "home"
    monkeypatch.setenv("CODEX_HOME", str(path))
    monkeypatch.setenv("CODEX_THREAD_ID", THREAD)
    return path


def prompt(watch, monkeypatch, **fields):
    payload = dict(session_id=THREAD, turn_id=TURN, hook_event_name="UserPromptSubmit", prompt="A private test prompt", **fields)
    monkeypatch.setattr(watch.sys, "stdin", io.StringIO(watch.compact(payload)))
    assert watch.main(["hook"]) == 0


def trusted(watch, monkeypatch, turn=TURN, state="trusted"):
    calls = []

    def inspect(_home, thread, executable=None, need_turn=False):
        calls.append((thread, executable, need_turn))
        return watch.SessionInspection({"state": state}, turn=turn)

    monkeypatch.setattr(watch, "inspect_session", inspect)
    return calls


def adopt(watch, store, receipt):
    store.activate(THREAD)
    marker = store.epochs.read(THREAD)
    evidence = watch.VerifiedBootstrap(receipt, marker, watch.SessionInspection({"state": "trusted"}, TURN))
    store.adopt_bootstrap(THREAD, evidence)
    return {"hook_ready": store.ready(THREAD)}


def test_first_prompt_records_only_bounded_evidence_without_sqlite(watch, home, monkeypatch, capsys):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("the unenrolled hook must not open SQLite or contact Codex")

    monkeypatch.setattr(watch.sqlite3, "connect", forbidden)
    monkeypatch.setattr(watch, "hook_inventory", forbidden)
    prompt(watch, monkeypatch)
    assert capsys.readouterr().out == ""
    cache = watch.Bootstrap(home)
    receipt = cache.candidate(THREAD)
    assert receipt["turn"] == TURN
    assert receipt["revision"] == watch.revision()
    assert b"private test prompt" not in cache.path.read_bytes()
    assert stat.S_IMODE(cache.path.stat().st_mode) == 0o600
    assert stat.S_IMODE(cache.root.stat().st_mode) == 0o700
    assert not (cache.root / "state.sqlite").exists()
    assert not list((cache.root / "epochs").iterdir())


def test_activation_adopts_current_turn_without_another_prompt(watch, home, monkeypatch):
    prompt(watch, monkeypatch)
    calls = trusted(watch, monkeypatch)
    with contextlib.closing(watch.Store(home)) as store:
        result = watch.activate_chat(store, THREAD).result
        assert result["hook_ready"]
        assert not result["needs_prompt"]
        assert result["readiness"]["next_action"] == "start"
        assert "active_turn" not in result["readiness"]["hooks"]
        assert store.ready(THREAD)
        assert watch.Bootstrap(home).candidate(THREAD) is None
        marker = store.epochs.read(THREAD)
        repeated = watch.activate_chat(store, THREAD).result
        assert repeated["hook_ready"]
        assert store.epochs.read(THREAD) == marker
    assert calls == [(THREAD, None, True), (THREAD, None, False)]


@pytest.mark.parametrize("operation", ["activate", "start"])
@pytest.mark.parametrize("case", ["absent", "wrong-turn", "completed-turn", "expired", "future", "old-revision", "consumed", "unknown", "disabled", "needs-review"])
def test_unverifiable_evidence_enrolls_and_keeps_the_genuine_prompt_fallback(watch, home, monkeypatch, case, operation):
    if case != "absent":
        prompt(watch, monkeypatch)
    cache = watch.Bootstrap(home)
    if case in ("expired", "future", "old-revision", "consumed"):
        receipts = cache.read()
        if case == "consumed":
            receipts[THREAD]["consumed"] = True
        elif case == "old-revision":
            receipts[THREAD]["revision"] = "0" * 64
        else:
            receipts[THREAD]["observed"] += -watch.BOOTSTRAP_RETENTION if case == "expired" else 86400
        watch.atomic_json(cache.path, {"version": 1, "receipts": receipts})
    state = case if case in ("unknown", "disabled", "needs-review") else "trusted"
    turn = str(uuid.uuid4()) if case == "wrong-turn" else None if case == "completed-turn" else TURN
    trusted(watch, monkeypatch, turn=turn, state=state)
    monkeypatch.setattr(watch, "queue_supported", lambda _executable: True)
    with contextlib.closing(watch.Store(home)) as store:
        if operation == "activate":
            result = watch.activate_chat(store, THREAD).result["readiness"]
        else:
            args = watch.parser().parse_args(["start", "--after", "1h", "--label", "Fallback", "--codex", sys.executable])
            with pytest.raises(watch.ReadinessError) as refused:
                watch.arm(store, types.SimpleNamespace(available=lambda: None), THREAD, watch.build_spec(args))
            result = refused.value.readiness
            assert not store.execute("SELECT id FROM runs").fetchall()
        assert not store.ready(THREAD)
        assert store.epochs.read(THREAD) is not None
        assert result["next_action"] == ({"disabled": "enable-hooks", "needs-review": "review-hooks"}.get(case, "send-prompt"))
        watch.hook(store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "Continue"})
        assert store.ready(THREAD)


@pytest.mark.parametrize(
    "fields",
    [{"hook_event_name": "SessionStart"}, {"prompt": '{"toolkit_watch":1,"id":"obsolete"}'}, {"turn_id": None}, {"turn_id": "invalid"}, {"agent_id": str(uuid.UUID(int=3))}, {"agent_type": "worker"}],
)
def test_non_main_or_nonordinary_inputs_never_create_evidence(watch, home, monkeypatch, fields):
    payload = {"session_id": THREAD, "turn_id": TURN, "hook_event_name": "UserPromptSubmit", "prompt": "Question"}
    payload.update(fields)
    monkeypatch.setattr(watch.sys, "stdin", io.StringIO(json.dumps(payload)))
    assert watch.main(["hook"]) == 0
    assert not home.exists()


def test_receipt_replacement_during_inspection_cannot_be_adopted(watch, home, monkeypatch):
    prompt(watch, monkeypatch)

    def inspect(*_args, **_kwargs):
        watch.Bootstrap(home).record(THREAD, TURN)
        return watch.SessionInspection({"state": "trusted"}, turn=TURN)

    monkeypatch.setattr(watch, "inspect_session", inspect)
    with contextlib.closing(watch.Store(home)) as store:
        assert watch.activate_chat(store, THREAD).result["needs_prompt"]
        assert not store.ready(THREAD)


def test_receipt_expiring_during_inspection_cannot_be_adopted(watch, home, monkeypatch):
    prompt(watch, monkeypatch)
    now = time.time()

    def inspect(*_args, **_kwargs):
        monkeypatch.setattr(watch.time, "time", lambda: now + watch.BOOTSTRAP_RETENTION + 1)
        return watch.SessionInspection({"state": "trusted"}, turn=TURN)

    monkeypatch.setattr(watch, "inspect_session", inspect)
    with contextlib.closing(watch.Store(home)) as store:
        assert watch.activate_chat(store, THREAD).result["needs_prompt"]


def test_handoff_rechecks_enrollment_and_invalidates_the_prompt_epoch(watch, home, monkeypatch):
    prompt(watch, monkeypatch)
    trusted(watch, monkeypatch)
    with contextlib.closing(watch.Store(home)) as store:
        watch.activate_chat(store, THREAD)
        before = store.epochs.read(THREAD)
        assert not watch.unenrolled_prompt(home, {"session_id": THREAD, "turn_id": TURN})
        prompt(watch, monkeypatch)
        after = store.epochs.read(THREAD)
        assert before["token"] != after["token"]
        assert before["prompt"] != after["prompt"]
        assert store.ready(THREAD)


def test_deactivation_allows_fresh_one_prompt_reactivation(watch, home, monkeypatch):
    prompt(watch, monkeypatch)
    trusted(watch, monkeypatch)
    with contextlib.closing(watch.Store(home)) as store:
        watch.activate_chat(store, THREAD)
        store.deactivate(THREAD)
        prompt(watch, monkeypatch)
        assert watch.Bootstrap(home).candidate(THREAD)
        assert watch.activate_chat(store, THREAD).result["hook_ready"]


def test_cache_capacity_and_cleanup_have_a_fixed_file_count(watch, home, monkeypatch):
    cache = watch.Bootstrap(home)
    for index in range(watch.BOOTSTRAP_CAPACITY + 4):
        cache.record(str(uuid.UUID(int=index + 1)), TURN)
    assert len(cache.read()) == watch.BOOTSTRAP_CAPACITY
    assert cache.candidate(str(uuid.UUID(int=1))) is None
    assert cache.path.stat().st_size <= watch.BOOTSTRAP_LIMIT
    assert {path.name for path in cache.root.iterdir()} == {"bootstrap.json", "bootstrap.lock"}
    with cache.locked():
        pending = cache.path.with_name(".pending-bootstrap.json")
        pending.write_bytes(b"interrupted")
        pending.chmod(0o600)
    later = time.time() + watch.BOOTSTRAP_RETENTION + 1
    monkeypatch.setattr(watch.time, "time", lambda: later)
    cache.collect()
    assert cache.read() == {}
    assert not cache.path.with_name(".pending-bootstrap.json").exists()


def test_consumption_preserves_a_newer_receipt(watch, home):
    cache = watch.Bootstrap(home)
    cache.record(THREAD, TURN)
    previous = cache.candidate(THREAD)
    cache.record(THREAD, TURN)
    current = cache.candidate(THREAD)
    cache.consume(THREAD, previous)
    assert cache.candidate(THREAD) == current


@pytest.mark.parametrize("corruption", [b'{"version":99,"receipts":{}}', b"x" * (256 * 1024 + 1)])
def test_bad_cache_is_not_overwritten_or_allowed_to_block_prompts(watch, home, monkeypatch, capsys, corruption):
    cache = watch.Bootstrap(home)
    cache.record(THREAD, TURN)
    cache.path.write_bytes(corruption)
    prompt(watch, monkeypatch)
    assert capsys.readouterr().out == ""
    assert cache.path.read_bytes() == corruption
    trusted(watch, monkeypatch)
    with contextlib.closing(watch.Store(home)) as store:
        assert watch.activate_chat(store, THREAD).result["needs_prompt"]


@pytest.mark.parametrize("corruption", [b"", b"not json", b"\xff", b"[]", b'{"version":1,"receipts":[]}', b'{"version":1,"receipts":{"bad":{}}}'])
def test_genuine_prompt_repairs_disposable_corruption_without_an_archive(watch, home, monkeypatch, capsys, corruption):
    cache = watch.Bootstrap(home)
    cache.record(THREAD, TURN)
    cache.path.write_bytes(corruption)
    with pytest.raises(watch.CorruptBootstrap):
        cache.candidate(THREAD)
    assert cache.path.read_bytes() == corruption
    prompt(watch, monkeypatch)
    assert capsys.readouterr().out == ""
    assert cache.candidate(THREAD)["turn"] == TURN
    trusted(watch, monkeypatch)
    with contextlib.closing(watch.Store(home)) as store:
        assert watch.activate_chat(store, THREAD).result["hook_ready"]
    assert not list(cache.root.glob("*backup*"))


def test_gc_repairs_corruption_without_creating_evidence(watch, home):
    cache = watch.Bootstrap(home)
    cache.record(THREAD, TURN)
    cache.path.write_bytes(b"truncated")
    cache.collect()
    assert cache.read() == {}
    assert cache.candidate(THREAD) is None


def test_unsafe_pending_bytes_are_not_removed_by_repair(watch, home):
    cache = watch.Bootstrap(home)
    cache.record(THREAD, TURN)
    cache.path.write_bytes(b"truncated")
    pending = cache.path.with_name(".pending-bootstrap.json")
    pending.write_bytes(b"unsafe")
    pending.chmod(0o644)
    with pytest.raises(ValueError, match=r"\S"):
        cache.collect()
    assert pending.read_bytes() == b"unsafe"
    assert cache.path.read_bytes() == b"truncated"


def test_cache_lock_contention_is_best_effort(watch, home, monkeypatch, capsys):
    cache = watch.Bootstrap(home)
    with cache.locked():
        started = time.monotonic()
        prompt(watch, monkeypatch)
    assert time.monotonic() - started < 1
    assert capsys.readouterr().out == ""
    assert cache.candidate(THREAD) is None


def test_cache_links_and_permissions_are_rejected(watch, home):
    cache = watch.Bootstrap(home)
    cache.record(THREAD, TURN)
    target = cache.path.with_name("target")
    cache.path.rename(target)
    cache.path.symlink_to(target)
    with pytest.raises(ValueError, match=r"\S"):
        cache.read()
    cache.path.unlink()
    os.link(str(target), str(cache.path))
    with pytest.raises(ValueError, match=r"\S"):
        cache.read()
    cache.path.unlink()
    target.rename(cache.path)
    cache.path.chmod(0o644)
    with pytest.raises(ValueError, match=r"\S"):
        cache.read()


def test_sql_failure_during_adoption_never_establishes_readiness(watch, home, monkeypatch):
    prompt(watch, monkeypatch)
    receipt = watch.Bootstrap(home).candidate(THREAD)
    with contextlib.closing(watch.Store(home)) as store:
        store.execute("CREATE TRIGGER broken_observation BEFORE INSERT ON maintenance WHEN NEW.key LIKE 'prompt:%' BEGIN SELECT RAISE(ABORT,'test failure'); END")
        with pytest.raises(sqlite3.IntegrityError, match=r"\S"):
            adopt(watch, store, receipt)
        assert not store.ready(THREAD)
        assert watch.Bootstrap(home).candidate(THREAD) is None
        assert watch.Bootstrap(home).read()[THREAD]["consumed"]


def test_read_only_checks_never_consume_bootstrap_evidence(watch, home, monkeypatch):
    prompt(watch, monkeypatch)
    cache = watch.Bootstrap(home)
    before = cache.path.read_bytes()
    trusted(watch, monkeypatch)
    with contextlib.closing(watch.Store(home, readonly=True)) as store:
        assert watch.readiness(store, THREAD)["next_action"] == "start"
    assert cache.path.read_bytes() == before
    assert not (cache.root / "state.sqlite").exists()


def test_enrollment_between_initial_marker_check_and_handoff_still_invalidates(watch, home, monkeypatch, capsys):
    prompt(watch, monkeypatch)
    capsys.readouterr()
    receipt = watch.Bootstrap(home).candidate(THREAD)
    before = []
    original = watch.unenrolled_prompt

    def raced(path, payload, *_args):
        with contextlib.closing(watch.Store(home)) as store:
            assert adopt(watch, store, receipt)["hook_ready"]
            before.append(store.epochs.read(THREAD))
        return original(path, payload)

    monkeypatch.setattr(watch, "unenrolled_prompt", raced)
    prompt(watch, monkeypatch)
    assert capsys.readouterr().out == ""
    with contextlib.closing(watch.Store(home)) as store:
        after = store.epochs.read(THREAD)
        assert before[0]["token"] != after["token"]
        assert before[0]["prompt"] != after["prompt"]
        assert store.ready(THREAD)


def test_failed_epoch_publication_rolls_back_observation(watch, home, monkeypatch):
    prompt(watch, monkeypatch)
    receipt = watch.Bootstrap(home).candidate(THREAD)
    original = watch.atomic_json

    def write(path, value, **kwargs):
        if path.name == THREAD:
            raise OSError("test publication failure")
        return original(path, value, **kwargs)

    monkeypatch.setattr(watch, "atomic_json", write)
    with contextlib.closing(watch.Store(home)) as store:
        with pytest.raises(OSError, match=r"\S"):
            adopt(watch, store, receipt)
        assert not store.ready(THREAD)
    assert watch.Bootstrap(home).candidate(THREAD) == receipt


def test_disposable_receipts_do_not_request_durable_sync(watch, home, monkeypatch):
    def forbidden(*_args):
        raise AssertionError("disposable evidence must not request durable syncing")

    monkeypatch.setattr(watch.os, "fsync", forbidden)
    watch.Bootstrap(home).record(THREAD, TURN)
    assert watch.Bootstrap(home).candidate(THREAD)


@pytest.mark.parametrize("failure", ["cache-lock", "cache-write", "no-turn-id"])
def test_new_prompt_during_verification_invalidates_even_when_cache_is_unavailable(watch, home, monkeypatch, failure):
    prompt(watch, monkeypatch)
    cache = watch.Bootstrap(home)

    def inspect(*_args, **_kwargs):
        assert watch.Invalidations(home, create=False).read(THREAD) is not None
        if failure == "cache-lock":
            with cache.locked():
                prompt(watch, monkeypatch)
        elif failure == "cache-write":
            with monkeypatch.context() as patch:
                patch.setattr(watch.Bootstrap, "record", lambda *_args: (_ for _ in ()).throw(OSError("test failure")))
                prompt(watch, monkeypatch)
        else:
            payload = {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "Changed direction"}
            monkeypatch.setattr(watch.sys, "stdin", io.StringIO(json.dumps(payload)))
            assert watch.main(["hook"]) == 0
        return watch.SessionInspection({"state": "trusted"}, TURN)

    monkeypatch.setattr(watch, "inspect_session", inspect)
    with contextlib.closing(watch.Store(home)) as store:
        with pytest.raises(ValueError, match=r"\S"):
            watch.activate_chat(store, THREAD)
        assert store.ready(THREAD)  # The newer prompt legitimately established its own readiness.


def test_consumed_receipt_cannot_be_reused_after_cleanup_failure(watch, home, monkeypatch):
    prompt(watch, monkeypatch)
    trusted(watch, monkeypatch)

    def unavailable(*_args):
        raise TimeoutError("test cleanup lock failure")

    monkeypatch.setattr(watch.Bootstrap, "consume", unavailable)
    with contextlib.closing(watch.Store(home)) as store:
        assert watch.activate_chat(store, THREAD).result["hook_ready"]
        assert watch.Bootstrap(home).read()[THREAD]["consumed"]
        store.deactivate(THREAD)
        assert watch.activate_chat(store, THREAD).result["needs_prompt"]


def test_overflowing_timestamp_remains_a_cache_validation_error(watch, home, monkeypatch, capsys):
    cache = watch.Bootstrap(home)
    cache.record(THREAD, TURN)
    receipts = cache.read()
    receipts[THREAD]["observed"] = 10**400
    cache.path.write_text(json.dumps({"version": 1, "receipts": receipts}))
    with pytest.raises(ValueError, match=r"\S"):
        cache.candidate(THREAD)
    prompt(watch, monkeypatch)
    assert capsys.readouterr().out == ""


def test_prompt_timing_out_during_initial_publication_is_checked_after_enrollment(watch, home, monkeypatch):
    prompt(watch, monkeypatch)
    current_turn = [TURN]
    newer_turn = str(uuid.UUID(int=99))
    original = watch.atomic_json
    raced = []

    def publish(path, value, **kwargs):
        if path.name == THREAD and not raced:
            raced.append(True)
            payload = {"session_id": THREAD, "turn_id": newer_turn, "hook_event_name": "UserPromptSubmit", "prompt": "Changed direction"}
            monkeypatch.setattr(watch.sys, "stdin", io.StringIO(json.dumps(payload)))
            assert watch.main(["hook"]) == 0
            current_turn[0] = newer_turn
        return original(path, value, **kwargs)

    def inspect(*_args, **_kwargs):
        return watch.SessionInspection({"state": "trusted"}, current_turn[0])

    monkeypatch.setattr(watch, "atomic_json", publish)
    monkeypatch.setattr(watch, "inspect_session", inspect)
    with contextlib.closing(watch.Store(home)) as store:
        assert watch.activate_chat(store, THREAD).result["needs_prompt"]
        assert not store.ready(THREAD)
