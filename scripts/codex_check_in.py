#!/usr/bin/env python3
"""Token-free, cancellable Codex check-ins with persistent KDE notifications."""

import argparse
import ast
import contextlib
import fcntl
import html
import json
import math
import os
import signal
import stat
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path

LIMIT = 65536


def owned(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1 or info.st_mode & 0o077:
        raise ValueError("unsafe private check-in file: " + str(path))
    return json.loads(path.read_text())


def private_dir(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("check-in directory must be owned and private")


def atomic(path, value):
    if path.exists() or path.is_symlink():
        owned(path)
    fd, name = tempfile.mkstemp(prefix=".check-in-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        Path(name).replace(str(path))
    finally:
        with contextlib.suppress(FileNotFoundError):
            Path(name).unlink()


def command(argv, folder, timeout=20):
    """Run reviewed argv without a shell, bounding output, time and descendants."""
    with tempfile.TemporaryFile(dir=str(folder)) as out, tempfile.TemporaryFile(dir=str(folder)) as err:
        process = subprocess.Popen(argv, stdout=out, stderr=err, start_new_session=True)
        end = time.monotonic() + timeout
        try:
            while process.poll() is None:
                if time.monotonic() >= end or max(os.fstat(out.fileno()).st_size, os.fstat(err.fileno()).st_size) > LIMIT:
                    raise ValueError("check-in command exceeded time/output limit")
                time.sleep(0.05)
            if max(os.fstat(out.fileno()).st_size, os.fstat(err.fileno()).st_size) > LIMIT:
                raise ValueError("check-in command exceeded output limit")
            out.seek(0)
            err.seek(0)
            return {"exit": process.returncode, "stdout": out.read(LIMIT).decode("utf-8", "replace"), "stderr": err.read(LIMIT).decode("utf-8", "replace")}
        finally:
            if process.poll() is None:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait()


def notification_server(folder):
    values = {}
    for key, method, extra in (("bus", "GetId", []), ("owner", "GetNameOwner", ["org.freedesktop.Notifications"])):
        result = command(["gdbus", "call", "--session", "--dest", "org.freedesktop.DBus", "--object-path", "/org/freedesktop/DBus", "--method", "org.freedesktop.DBus." + method, *extra], folder)
        if result["exit"]:
            raise ValueError("notification server is unavailable")
        value = ast.literal_eval(result["stdout"].strip())
        if not isinstance(value, tuple) or len(value) != 1 or not isinstance(value[0], str):
            raise ValueError("invalid notification server identity")
        values[key] = value[0]
    if not values["owner"].startswith(":") or len(values["bus"]) != 32 or any(c not in "0123456789abcdef" for c in values["bus"]):
        raise ValueError("invalid notification bus/server identity")
    return values


def clear_notification(row, folder):
    ident = row.get("notification_id")
    if not isinstance(ident, int) or isinstance(ident, bool) or not 0 < ident < 2**32:
        return
    owner = row.get("notification_server")
    if not isinstance(owner, dict) or notification_server(folder) != owner:
        return
    result = command(
        ["gdbus", "call", "--session", "--dest", owner["owner"], "--object-path", "/org/freedesktop/Notifications", "--method", "org.freedesktop.Notifications.CloseNotification", str(ident)], folder
    )
    if result["exit"]:
        raise ValueError("could not clear the check-in notification")


def notify(row, folder):
    automatic = row["delivery"] == "auto"
    sent = row.get("queue_accepted") and row.get("wake_request_clean")
    if automatic and sent:
        title = "Codex automatic check-in sent"
        body = "The timer or condition fired and an automatic check-in was sent to your chat. Open Codex to see its response."
    elif automatic:
        title = "Codex needs your check-in"
        body = "Automatic chat delivery could not be confirmed. Please open this Codex chat and send ping."
    else:
        title = "Codex check-in requested"
        body = "The timer or condition fired. Please open this Codex chat and send ping. Automatic continuation was disabled."
    label = row.get("label") or row["thread"]
    title += ": " + label[:100]
    body = html.escape("Chat: " + label + "\nID: " + row["thread"] + "\nReason: " + row.get("reason", "Task check-in") + "\nTrigger: " + row.get("trigger", "condition") + "\n\n" + body)
    owner = notification_server(folder)
    argv = ["notify-send", "--app-name=Codex Check-in", "--urgency=critical", "--expire-time=0", "--print-id"]
    if row.get("notification_id") and row.get("notification_server") == owner:
        argv.append("--replace-id=" + str(row["notification_id"]))
    result = command([*argv, title, body], folder)
    if result["exit"]:
        raise ValueError("KDE notification failed: " + result["stderr"][:200])
    ident = int(result["stdout"].strip())
    if not 0 < ident < 2**32:
        raise ValueError("invalid notification ID")
    if notification_server(folder) != owner:
        raise ValueError("notification server changed during delivery")
    row["notification_server"] = owner
    return ident


def cancel(path, expected_thread=None):
    """Cancel by generation, never by signalling a possibly reused PID."""
    if not path.exists():
        return {"phase": "absent"}
    row = owned(path)
    if expected_thread and row["thread"] != expected_thread:
        raise ValueError("check-in belongs to another chat")
    request = path.with_name(path.name + ".cancel")
    atomic(request, {"token": row["token"]})
    clear_notification(row, path.parent)
    return {"phase": "cancellation requested", "token": row["token"]}


def cancelled(path, token):
    request = path.with_name(path.name + ".cancel")
    return request.exists() and owned(request).get("token") == token


def probe(argv, folder):
    result = command(argv, folder)
    if result["exit"]:
        raise ValueError("condition command failed")
    value = json.loads(result["stdout"])
    if not isinstance(value, dict) or not isinstance(value.get("ready"), bool):
        raise ValueError("condition must return a JSON object with boolean ready")
    return value["ready"]


def deliver(row, folder, message, codex="codex", remote=None):
    if row["delivery"] == "auto":
        text = "[Automatic check-in " + row["token"] + "; trigger=" + row["trigger"] + "] " + message
        argv = [codex, "queue", "--thread", row["thread"], "--message", text, "--resume"]
        if remote:
            argv.extend(["--remote", remote])
        try:
            result = command(argv, folder, timeout=30)
            row.update(queue_accepted=result["exit"] == 0, wake_request_clean=result["exit"] == 0 and not result["stderr"].strip(), queue_result=result)
        except (OSError, ValueError) as exc:
            row.update(queue_accepted=False, wake_request_clean=False, queue_error=str(exc))
    row["notification_id"] = notify(row, folder)


def watch(path, thread, after, poll, argv, delivery, message, stop=None, codex="codex", remote=None, label=None, reason=None):
    if not math.isfinite(after) or after <= 0 or not math.isfinite(poll) or poll <= 0:
        raise ValueError("deadline and poll interval must be finite and positive")
    if delivery not in ("auto", "notify"):
        raise ValueError("unknown check-in delivery")
    if argv is not None and (not isinstance(argv, list) or not argv or not all(isinstance(x, str) and x for x in argv)):
        raise ValueError("condition must be an explicit nonempty argv list")
    private_dir(path.parent)
    lock_path = path.with_name(path.name + ".lock")
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "a+") as lock:
        info = os.fstat(lock.fileno())
        if info.st_uid != os.getuid() or info.st_nlink != 1 or not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise ValueError("unsafe check-in lock")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        old = {}
        if path.exists():
            old = owned(path)
            if old["thread"] != thread:
                raise ValueError("state belongs to another chat")
        row = {
            "format": 1,
            "uid": os.getuid(),
            "token": uuid.uuid4().hex,
            "thread": thread,
            "label": label or thread,
            "reason": reason or "Task check-in",
            "pid": os.getpid(),
            "delivery": delivery,
            "phase": "waiting",
            "armed_unix": time.time(),
            "deadline_unix": time.time() + after,
            "poll_seconds": poll,
        }
        if old.get("notification_id") and not cancelled(path, old["token"]):
            row["notification_id"] = old["notification_id"]
            row["notification_server"] = old.get("notification_server")
        atomic(path, row)
        print("CHECK-IN ARMED " + row["token"] + " (" + delivery + ")", flush=True)
        stop = stop or threading.Event()
        end = time.monotonic() + after
        next_probe = time.monotonic()
        errors = 0
        try:
            while True:
                if stop.is_set() or cancelled(path, row["token"]):
                    clear_notification(row, path.parent)
                    row["phase"] = "cancelled"
                    return row
                now = time.monotonic()
                if now >= end:
                    row["trigger"] = "deadline"
                    break
                if argv and now >= next_probe:
                    try:
                        ready = probe(argv, path.parent)
                        errors = 0
                        row.pop("probe_error", None)
                        if ready:
                            row["trigger"] = "condition"
                            break
                    except (OSError, ValueError) as exc:
                        errors += 1
                        row["probe_error"] = str(exc)
                        if errors >= 3:
                            row["trigger"] = "condition-unavailable"
                            break
                    next_probe = time.monotonic() + poll
                    atomic(path, row)
                stop.wait(min(1, max(0, end - time.monotonic())))
            # Recheck after the probe/deadline and before an external message.
            if stop.is_set() or cancelled(path, row["token"]):
                clear_notification(row, path.parent)
                row["phase"] = "cancelled"
                return row
            row["phase"] = "firing"
            atomic(path, row)
            deliver(row, path.parent, message, codex, remote)
            if stop.is_set() or cancelled(path, row["token"]):
                clear_notification(row, path.parent)
                row["phase"] = "cancelled"
            else:
                row["phase"] = "fired"
            return row
        except BaseException as exc:
            row.update(phase="failed", error=str(exc))
            raise
        finally:
            row["finished_unix"] = time.time()
            atomic(path, row)
            print("CHECK-IN " + row["phase"].upper(), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("watch", "cancel", "status"))
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--thread", default=os.environ.get("CODEX_THREAD_ID"))
    parser.add_argument("--after", type=float, default=7200, help="one-shot deadline in seconds")
    parser.add_argument("--poll", type=float, default=120)
    parser.add_argument("--probe-argv", type=json.loads, help='reviewed command argv JSON; stdout must contain {"ready": bool}')
    parser.add_argument("--delivery", choices=("auto", "notify"), default="auto")
    parser.add_argument(
        "--message",
        default="Inspect the already approved task and current status. Continue within existing authorization; stop and ask for consequential new choices. Cancel this watcher/clear its notification on manual return.",
    )
    parser.add_argument("--label", help="chat title or descriptive label; always displayed with the full thread ID")
    parser.add_argument("--reason", help="human-readable purpose of this check-in")
    parser.add_argument("--codex", default="codex")
    parser.add_argument("--remote")
    args = parser.parse_args()
    if args.action == "status":
        print(json.dumps(owned(args.state) if args.state.exists() else {"phase": "absent"}))
        return
    if args.action == "cancel":
        print(json.dumps(cancel(args.state, args.thread)))
        return
    if not args.thread:
        parser.error("an exact --thread or CODEX_THREAD_ID is required")
    stop = threading.Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda _signum, _frame: stop.set())
    watch(args.state, args.thread, args.after, args.poll, args.probe_argv, args.delivery, args.message, stop, args.codex, args.remote, args.label, args.reason)


if __name__ == "__main__":
    main()
