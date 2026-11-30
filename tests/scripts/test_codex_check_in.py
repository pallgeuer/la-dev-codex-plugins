"""Behavioral checks; no real Codex messages or desktop notifications."""

import importlib.util
import stat
import sys
import threading
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "codex_check_in.py"


def unexpected_call(*_args, **_kwargs):
    raise AssertionError("unexpected external effect")


@pytest.fixture
def helper():
    spec = importlib.util.spec_from_file_location("check_in", str(SCRIPT))
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def state(tmp_path):
    tmp_path.chmod(0o700)
    return tmp_path / "watch.json"


def test_atomic_is_private_and_rejects_symlinks(helper, state):
    helper.atomic(state, {"value": 1})
    assert stat.S_IMODE(state.stat().st_mode) == 0o600
    target = state.with_name("target.json")
    target.write_text("{}")
    state.unlink()
    state.symlink_to(target)
    with pytest.raises(ValueError, match=r"\S"):
        helper.atomic(state, {"value": 2})
    assert target.read_text() == "{}"


def test_wrong_thread_cannot_cancel(helper, state):
    helper.atomic(state, {"thread": "other", "token": "generation"})
    with pytest.raises(ValueError, match=r"\S"):
        helper.cancel(state, "mine")
    assert not state.with_name(state.name + ".cancel").exists()


def test_cancel_is_bound_to_generation(helper, state):
    helper.atomic(state, {"thread": "mine", "token": "old"})
    helper.cancel(state, "mine")
    assert helper.cancelled(state, "old")
    assert not helper.cancelled(state, "new")


def test_deadline_delivers_once(helper, state, monkeypatch):
    calls = []
    monkeypatch.setattr(helper, "deliver", lambda *args: calls.append(args[0]["token"]))
    row = helper.watch(state, "mine", 0.01, 1, None, "auto", "already approved task")
    assert row["phase"] == "fired"
    assert row["trigger"] == "deadline"
    assert calls == [row["token"]]
    assert helper.owned(state)["token"] == row["token"]


def test_ready_condition_triggers_without_waiting_deadline(helper, state, monkeypatch):
    monkeypatch.setattr(helper, "probe", lambda *_args: True)
    monkeypatch.setattr(helper, "deliver", lambda *_args: None)
    row = helper.watch(state, "mine", 100, 1, ["reviewed-probe"], "auto", "approved")
    assert row["phase"] == "fired"
    assert row["trigger"] == "condition"


def test_waiting_condition_uses_deadline(helper, state, monkeypatch):
    monkeypatch.setattr(helper, "probe", lambda *_args: False)
    monkeypatch.setattr(helper, "deliver", lambda *_args: None)
    row = helper.watch(state, "mine", 0.01, 1, ["reviewed-probe"], "auto", "approved")
    assert row["trigger"] == "deadline"


def test_probe_error_has_bounded_retries(helper, state, monkeypatch):
    calls = []

    def failed(*_args):
        calls.append(1)
        raise ValueError("offline")

    monkeypatch.setattr(helper, "probe", failed)
    monkeypatch.setattr(helper, "deliver", lambda *_args: None)
    row = helper.watch(state, "mine", 10, 0.001, ["reviewed-probe"], "auto", "approved")
    assert len(calls) == 3
    assert row["trigger"] == "condition-unavailable"


def test_cancel_before_deadline_sends_nothing(helper, state, monkeypatch):
    stop = threading.Event()
    stop.set()
    monkeypatch.setattr(helper, "deliver", unexpected_call)
    row = helper.watch(state, "mine", 10, 1, None, "auto", "approved", stop)
    assert row["phase"] == "cancelled"


def test_cancel_after_probe_prevents_delivery(helper, state, monkeypatch):
    def ready(*_args):
        helper.cancel(state, "mine")
        return True

    monkeypatch.setattr(helper, "probe", ready)
    monkeypatch.setattr(helper, "deliver", unexpected_call)
    assert helper.watch(state, "mine", 10, 1, ["probe"], "auto", "approved")["phase"] == "cancelled"


def test_cancel_during_delivery_clears_new_notification(helper, state, monkeypatch):
    closed = []

    def delivery(row, *_args):
        helper.cancel(state, "mine")
        row["notification_id"] = 123

    monkeypatch.setattr(helper, "deliver", delivery)
    monkeypatch.setattr(helper, "clear_notification", lambda row, _folder: closed.append(row.get("notification_id")))
    row = helper.watch(state, "mine", 0.001, 1, None, "auto", "approved")
    assert row["phase"] == "cancelled"
    assert 123 in closed


@pytest.mark.parametrize(
    ("result", "accepted", "clean"),
    [
        ({"exit": 0, "stdout": "queued", "stderr": ""}, True, True),
        ({"exit": 0, "stdout": "queued", "stderr": "resume warning"}, True, False),
        ({"exit": 1, "stdout": "", "stderr": "no server"}, False, False),
    ],
)
def test_queue_ack_and_resume_warning_are_distinct(helper, state, monkeypatch, result, accepted, clean):
    calls = []

    def command(argv, _folder, timeout=20):
        assert timeout > 0
        calls.append(argv)
        return result

    monkeypatch.setattr(helper, "command", command)
    monkeypatch.setattr(helper, "notify", lambda *_args: 7)
    row = {"delivery": "auto", "token": "token", "thread": "exact-thread", "trigger": "deadline"}
    helper.deliver(row, state.parent, "approved work")
    assert row["queue_accepted"] is accepted
    assert row["wake_request_clean"] is clean
    assert calls[0][calls[0].index("--thread") + 1] == "exact-thread"
    assert "--resume" in calls[0]
    assert len(calls) == 1


def test_notify_only_never_queues(helper, state, monkeypatch):
    monkeypatch.setattr(helper, "command", unexpected_call)
    monkeypatch.setattr(helper, "notify", lambda *_args: 8)
    row = {"delivery": "notify"}
    helper.deliver(row, state.parent, "approved")
    assert row["notification_id"] == 8
    assert "queue_accepted" not in row


def test_queue_launch_failure_still_notifies(helper, state, monkeypatch):
    def missing(*_args, **_kwargs):
        raise FileNotFoundError("no codex")

    monkeypatch.setattr(helper, "command", missing)
    monkeypatch.setattr(helper, "notify", lambda *_args: 8)
    row = {"delivery": "auto", "token": "token", "thread": "thread", "trigger": "deadline"}
    helper.deliver(row, state.parent, "approved")
    assert row["queue_accepted"] is False
    assert row["notification_id"] == 8


def test_notification_is_persistent_and_has_owned_id(helper, state, monkeypatch):
    calls = []
    monkeypatch.setattr(helper, "notification_server", lambda _folder: {"bus": "a" * 32, "owner": ":1.42"})

    def command(argv, *_args):
        calls.append(argv)
        return {"exit": 0, "stdout": "123\n", "stderr": ""}

    monkeypatch.setattr(helper, "command", command)
    assert helper.notify({"delivery": "notify", "thread": "chat-123", "label": "Backup refactor", "reason": "Mirror finished"}, state.parent) == 123
    assert "--expire-time=0" in calls[0]
    assert "--urgency=critical" in calls[0]
    assert "Backup refactor" in calls[0][-2]
    assert "Backup refactor" in calls[0][-1]
    assert "chat-123" in calls[0][-1]
    assert "Mirror finished" in calls[0][-1]
    helper.clear_notification({"notification_id": 123, "notification_server": {"bus": "a" * 32, "owner": ":1.42"}}, state.parent)
    assert calls[-1][-1] == "123"


@pytest.mark.parametrize("payload", ["{}", '{"ready":1}', "not JSON"])
def test_invalid_probe_is_not_success(helper, state, monkeypatch, payload):
    monkeypatch.setattr(helper, "command", lambda *_args: {"exit": 0, "stdout": payload, "stderr": ""})
    with pytest.raises(ValueError, match=r"\S"):
        helper.probe(["probe"], state.parent)


def test_command_output_and_timeout_limits(helper, state):
    with pytest.raises(ValueError, match=r"\S"):
        helper.command([sys.executable, "-c", 'print("x"*100000)'], state.parent)
    with pytest.raises(ValueError, match=r"\S"):
        helper.command([sys.executable, "-c", "import time;time.sleep(10)"], state.parent, timeout=0.05)


def test_active_watcher_excludes_duplicate(helper, state, monkeypatch):
    checked = []

    def delivery(*_args):
        with pytest.raises(BlockingIOError):
            helper.watch(state, "mine", 1, 1, None, "auto", "second")
        checked.append(True)

    monkeypatch.setattr(helper, "deliver", delivery)
    helper.watch(state, "mine", 0.001, 1, None, "auto", "first")
    assert checked == [True]


@pytest.mark.parametrize(("after", "poll"), [(0, 1), (1, 0), (float("nan"), 1), (float("inf"), 1)])
def test_invalid_times_refused_before_state(helper, state, after, poll):
    with pytest.raises(ValueError, match=r"\S"):
        helper.watch(state, "mine", after, poll, None, "auto", "approved")
    assert not state.exists()


def test_rearming_preserves_notification_until_manual_clear(helper, state, monkeypatch):
    helper.atomic(state, {"thread": "mine", "token": "old", "notification_id": 33, "phase": "fired"})
    observed = []
    monkeypatch.setattr(helper, "deliver", lambda row, *_args: observed.append(row.get("notification_id")))
    monkeypatch.setattr(helper, "clear_notification", unexpected_call)
    row = helper.watch(state, "mine", 0.001, 1, None, "auto", "approved")
    assert row["token"] != "old"
    assert observed == [33]


def test_notification_identity_is_markup_safe(helper, state, monkeypatch):
    calls = []
    monkeypatch.setattr(helper, "notification_server", lambda _folder: {"bus": "a" * 32, "owner": ":1.42"})

    def command(argv, *_args):
        calls.append(argv)
        return {"exit": 0, "stdout": "123", "stderr": ""}

    monkeypatch.setattr(helper, "command", command)
    helper.notify({"delivery": "notify", "thread": "full-chat-id", "label": "<untrusted>", "reason": "A&B"}, state.parent)
    body = calls[0][-1]
    assert "&lt;untrusted&gt;" in body
    assert "A&amp;B" in body
    assert "full-chat-id" in body


def test_signal_after_probe_clears_previous_notification(helper, state, monkeypatch):
    helper.atomic(state, {"thread": "mine", "token": "old", "notification_id": 33, "phase": "fired"})
    stop = threading.Event()
    closed = []

    def ready(*_args):
        stop.set()
        return True

    monkeypatch.setattr(helper, "probe", ready)
    monkeypatch.setattr(helper, "clear_notification", lambda row, _folder: closed.append(row.get("notification_id")))
    monkeypatch.setattr(helper, "deliver", unexpected_call)
    row = helper.watch(state, "mine", 10, 1, ["probe"], "auto", "approved", stop)
    assert row["phase"] == "cancelled"
    assert closed == [33]


@pytest.mark.parametrize("server", [{"bus": "a" * 32, "owner": ":1.new"}, {"bus": "b" * 32, "owner": ":1.old"}])
def test_notification_from_previous_server_is_never_closed(helper, state, monkeypatch, server):
    monkeypatch.setattr(helper, "notification_server", lambda _folder: server)
    monkeypatch.setattr(helper, "command", unexpected_call)
    helper.clear_notification({"notification_id": 1, "notification_server": {"bus": "a" * 32, "owner": ":1.old"}}, state.parent)


def test_cancelled_notification_is_not_inherited(helper, state, monkeypatch):
    helper.atomic(state, {"thread": "mine", "token": "old", "notification_id": 33, "phase": "fired"})
    helper.atomic(state.with_name(state.name + ".cancel"), {"token": "old"})
    seen = []
    monkeypatch.setattr(helper, "deliver", lambda row, *_args: seen.append(row.get("notification_id")))
    helper.watch(state, "mine", 0.001, 1, None, "auto", "approved")
    assert seen == [None]
