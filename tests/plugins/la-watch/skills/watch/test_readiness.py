"""Readiness decisions and bounded access to the existing Codex hook inventory."""

import base64
import contextlib
import hashlib
import importlib.util
import json
import pathlib
import socket
import struct
import tempfile
import threading
import time

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[5] / "plugins/la-watch/skills/watch/scripts/watch.py"
THREAD = "11111111-1111-4111-8111-111111111111"


@pytest.fixture
def watch():
    spec = importlib.util.spec_from_file_location("watch_readiness_test", str(SCRIPT))
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inventory(state="trusted", content=False):
    source = SCRIPT.parents[3] / "hooks/hooks.json"
    return {
        "cwd": str(SCRIPT.parents[6]),
        "hooks": [
            {
                "eventName": event,
                "source": "plugin",
                "sourcePath": str(source),
                "handlerType": "command",
                "async": False,
                "matcher": None,
                "enabled": True,
                "key": event,
                "currentHash": "sha256:declaration" + ("/sha256:contents" if content else ""),
                "trustStatus": state,
            }
            for event in ("sessionStart", "userPromptSubmit")
        ],
        "warnings": [],
        "errors": [],
    }


@pytest.mark.parametrize(
    ("state", "code", "action"),
    [
        ("trusted", "ready", "start"),
        ("needs-review", "hooks-need-review", "review-hooks"),
        ("disabled", "hooks-disabled", "enable-hooks"),
        ("missing", "hooks-missing", "inspect-hooks"),
        ("changed", "hooks-changed", "resume-chat"),
        ("unknown", "ready", "start"),
    ],
)
def test_readiness_distinguishes_trust_from_the_real_prompt(watch, tmp_path, monkeypatch, state, code, action):
    monkeypatch.setattr(watch, "hook_inventory", lambda *_args: {"state": state})
    with contextlib.closing(watch.Store(tmp_path / "home")) as store:
        store.activate(THREAD)
        watch.hook(store, {"session_id": THREAD, "hook_event_name": "UserPromptSubmit", "prompt": "Begin"})
        result = watch.readiness(store, THREAD)
        assert result["code"] == code
        assert result["next_action"] == action
        assert result["hooks"]["state"] == state


@pytest.mark.parametrize("state", ["trusted", "unknown"])
def test_trust_or_unavailable_inventory_never_establishes_prompt_readiness(watch, tmp_path, monkeypatch, state):
    monkeypatch.setattr(watch, "hook_inventory", lambda *_args: {"state": state})
    home = tmp_path / "home"
    with contextlib.closing(watch.Store(home, readonly=True)) as store:
        assert watch.readiness(store, THREAD)["next_action"] == "start"
        assert watch.readiness(store, None)["next_action"] == "select-thread"
    assert not home.exists()
    with contextlib.closing(watch.Store(home)) as store:
        store.activate(THREAD)
        assert watch.readiness(store, THREAD)["next_action"] == "send-prompt"
        watch.hook(store, {"session_id": THREAD, "hook_event_name": "SessionStart", "source": "resume"})
        assert watch.readiness(store, THREAD)["next_action"] == "send-prompt"


def read_exact(connection, size):
    result = bytearray()
    while len(result) < size:
        data = connection.recv(size - len(result))
        if not data:
            raise EOFError()
        result.extend(data)
    return bytes(result)


def client_frame(connection):
    first, second = read_exact(connection, 2)
    assert first == 129
    assert second & 128
    length = second & 127
    if length == 126:
        length = struct.unpack("!H", read_exact(connection, 2))[0]
    mask = read_exact(connection, 4)
    data = read_exact(connection, length)
    return json.loads(bytes(value ^ mask[index % 4] for index, value in enumerate(data)).decode())


def server_frame(data, opcode=1, final=True):
    first = opcode | (128 if final else 0)
    if len(data) < 126:
        return bytes((first, len(data))) + data
    if len(data) < 65536:
        return bytes((first, 126)) + struct.pack("!H", len(data)) + data
    return bytes((first, 127)) + struct.pack("!Q", len(data)) + data


@contextlib.contextmanager
def daemon(watch, tmp_path, monkeypatch, loaded, fresh, mode="normal", turns=None):
    calls = []
    errors = []

    def serve(listener):
        try:
            with contextlib.closing(listener.accept()[0]) as connection:
                connection.settimeout(2)
                header = bytearray()
                while not header.endswith(b"\r\n\r\n"):
                    header.extend(read_exact(connection, 1))
                key = next(line.split(b": ", 1)[1] for line in header.split(b"\r\n") if line.startswith(b"Sec-WebSocket-Key:"))
                digest = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
                if mode == "bad-handshake":
                    digest = b"invalid"
                connection.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + digest + b"\r\n\r\n")
                if mode == "bad-handshake":
                    return
                responses = [{"userAgent": "test/0.174.0"}, {"data": [loaded]}, {"data": [fresh]}]
                if turns is not None:
                    responses.append({"data": turns})
                for payload in responses:
                    request = client_frame(connection)
                    if request.get("method") == "initialized":
                        calls.append(request)
                        request = client_frame(connection)
                    calls.append(request)
                    failed = (mode == "rpc-error" and request["method"] == "hooks/list") or (mode == "turn-error" and request["method"] == "thread/turns/list")
                    response = {"error": {"code": -32600}} if failed else {"result": payload}
                    response["id"] = request["id"]
                    data = json.dumps(response).encode()
                    if mode == "fragmented":
                        connection.sendall(server_frame(data[:8], final=False) + server_frame(b"ping", opcode=9) + server_frame(data[8:], opcode=0))
                        first, second = read_exact(connection, 2)
                        assert first == 138
                        assert second == 132
                        mask = read_exact(connection, 4)
                        assert bytes(value ^ mask[index % 4] for index, value in enumerate(read_exact(connection, 4))) == b"ping"
                    elif mode == "oversized":
                        connection.sendall(b"\x81\x7f" + struct.pack("!Q", 2**40))
                        return
                    else:
                        connection.sendall(server_frame(data))
                    if "error" in response:
                        return
        except (BrokenPipeError, ConnectionResetError, EOFError):
            pass
        except BaseException as exc:
            errors.append(exc)

    def command(argv, **kwargs):
        assert argv == ["/fake/codex", "app-server", "daemon", "version"]
        assert kwargs["env"]["CODEX_HOME"] == str(tmp_path / "home")
        return {"stdout": json.dumps({"status": "running", "socketPath": str(advertised)}), "returncode": 0, "stop": None}

    with tempfile.TemporaryDirectory(prefix="watch-socket-", dir="/tmp") as directory, socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener, contextlib.ExitStack() as cleanup:
        path = pathlib.Path(directory) / "ws"
        listener.bind(str(path))
        path.chmod(0o600)
        listener.listen(1)
        listener.settimeout(2)
        advertised = path
        if mode == "alias":
            advertised = tmp_path / "alias"
            advertised.symlink_to(path)
            cleanup.callback(advertised.unlink)
        monkeypatch.setattr(watch, "command", command)
        thread = threading.Thread(target=serve, args=(listener,))
        thread.start()
        try:
            yield calls
        finally:
            thread.join(3)
            assert not thread.is_alive()
            assert not errors


@pytest.mark.parametrize("mode", ["normal", "fragmented", "alias"])
def test_real_transport_queries_the_loaded_chat_and_its_directory(watch, tmp_path, monkeypatch, mode):
    loaded, fresh = inventory(), inventory(content=True)
    with daemon(watch, tmp_path, monkeypatch, loaded, fresh, mode) as calls:
        assert watch.hook_inventory(tmp_path / "home", THREAD, "/fake/codex") == {"state": "trusted"}
    assert [call["method"] for call in calls] == ["initialize", "initialized", "hooks/list", "hooks/list"]
    assert calls[2]["params"] == {"threadId": THREAD}
    assert calls[3]["params"] == {"cwds": [loaded["cwd"]]}
    assert not (tmp_path / "home").exists()


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("untrusted", "needs-review"),
        ("modified", "needs-review"),
        ("disabled", "disabled"),
        ("missing", "missing"),
        ("other-plugin", "missing"),
        ("environment", "missing"),
        ("declaration", "changed"),
        ("loaded-untrusted", "changed"),
        ("warning", "unknown"),
        ("error", "unknown"),
        ("duplicate", "unknown"),
        ("malformed", "unknown"),
    ],
)
def test_fresh_trust_and_inventory_changes_are_classified(watch, tmp_path, monkeypatch, change, expected):
    loaded, fresh = inventory(), inventory(content=True)
    item = fresh["hooks"][0]
    if change in ("untrusted", "modified"):
        item["trustStatus"] = change
    elif change == "disabled":
        item["enabled"] = False
    elif change == "missing":
        fresh["hooks"].pop()
    elif change == "other-plugin":
        item["sourcePath"] = "/somewhere/else/hooks/hooks.json"
    elif change == "environment":
        item["environmentId"] = "remote-environment"
    elif change == "declaration":
        item["currentHash"] = "sha256:new/sha256:contents"
    elif change == "loaded-untrusted":
        loaded["hooks"][0]["trustStatus"] = "untrusted"
    elif change == "warning":
        fresh["warnings"] = ["discovery warning"]
    elif change == "error":
        fresh["errors"] = [{"message": "discovery failed"}]
    elif change == "duplicate":
        fresh["hooks"].append(dict(item))
    elif change == "malformed":
        del item["enabled"]
    with daemon(watch, tmp_path, monkeypatch, loaded, fresh):
        result = watch.hook_inventory(tmp_path / "home", THREAD, "/fake/codex")
    assert result["state"] == expected


@pytest.mark.parametrize("mode", ["bad-handshake", "oversized", "rpc-error"])
def test_transport_errors_remain_unknown(watch, tmp_path, monkeypatch, mode):
    with daemon(watch, tmp_path, monkeypatch, inventory(), inventory(content=True), mode):
        result = watch.hook_inventory(tmp_path / "home", THREAD, "/fake/codex")
    assert result["state"] == "unknown"
    assert result["diagnostic"]


def test_stalled_frame_uses_the_overall_deadline(watch):
    left, right = socket.socketpair()
    connection = object.__new__(watch.HookConnection)
    connection.socket, connection.budget, connection.received = left, watch.Budget(0.05), 0
    try:
        right.sendall(b"\x81\x10")
        started = time.monotonic()
        with pytest.raises(socket.timeout):
            connection.message()
        assert time.monotonic() - started < 1
    finally:
        left.close()
        right.close()


@pytest.mark.parametrize("response", [{"status": "stopped"}, {"status": "running", "socketPath": "/does/not/exist"}, None])
def test_no_server_is_started_or_retried(watch, tmp_path, monkeypatch, response):
    calls = []

    def command(argv, **_kwargs):
        calls.append(argv)
        return {"stdout": json.dumps(response), "returncode": 0, "stop": None}

    monkeypatch.setattr(watch, "command", command)
    assert watch.hook_inventory(tmp_path / "home", THREAD, "/fake/codex")["state"] == "unknown"
    assert calls == [["/fake/codex", "app-server", "daemon", "version"]]
    assert not (tmp_path / "home").exists()


def test_unsafe_socket_is_not_connected(watch, tmp_path, monkeypatch):
    path = tmp_path / "socket"
    path.write_text("not a socket")
    monkeypatch.setattr(watch, "command", lambda *_args, **_kwargs: {"stdout": json.dumps({"status": "running", "socketPath": str(path)}), "returncode": 0, "stop": None})
    assert watch.hook_inventory(tmp_path, THREAD, "/fake/codex")["state"] == "unknown"


def test_activation_turn_lookup_returns_no_conversation_items(watch, tmp_path, monkeypatch):
    turn = {"id": THREAD, "status": "inProgress", "itemsView": "notLoaded", "items": []}
    with daemon(watch, tmp_path, monkeypatch, inventory(), inventory(content=True), turns=[turn]) as calls:
        result = watch.inspect_session(tmp_path / "home", THREAD, "/fake/codex", need_turn=True)
    assert result.hooks == {"state": "trusted"}
    assert result.turn == THREAD
    assert calls[-1] == {"id": 4, "method": "thread/turns/list", "params": {"threadId": THREAD, "limit": 1, "sortDirection": "desc", "itemsView": "notLoaded"}}


@pytest.mark.parametrize(
    "turns",
    [
        [],
        [{"id": THREAD, "status": "completed", "itemsView": "notLoaded", "items": []}],
        [{"id": THREAD, "status": "inProgress", "itemsView": "full", "items": []}],
        [{"id": "invalid", "status": "inProgress", "itemsView": "notLoaded", "items": []}],
    ],
)
def test_invalid_or_inactive_turn_cannot_supply_bootstrap_proof(watch, tmp_path, monkeypatch, turns):
    with daemon(watch, tmp_path, monkeypatch, inventory(), inventory(content=True), turns=turns):
        result = watch.inspect_session(tmp_path / "home", THREAD, "/fake/codex", need_turn=True)
    assert result.hooks["state"] == "trusted"
    assert result.turn is None


def test_turn_rpc_failure_preserves_successful_hook_trust(watch, tmp_path, monkeypatch):
    with daemon(watch, tmp_path, monkeypatch, inventory(), inventory(content=True), mode="turn-error", turns=[]):
        result = watch.inspect_session(tmp_path / "home", THREAD, "/fake/codex", need_turn=True)
    assert result.hooks == {"state": "trusted"}
    assert result.turn is None
    assert result.turn_diagnostic
