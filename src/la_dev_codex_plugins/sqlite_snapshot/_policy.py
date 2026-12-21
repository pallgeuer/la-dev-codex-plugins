"""SQLite snapshot outcomes and cooperative operation limits."""

import contextlib
import math
import re
import signal
import threading
import time
from pathlib import Path
from typing import NamedTuple, Optional


class SnapshotError(Exception):
    """The snapshot could not be accepted."""


class SnapshotBusy(SnapshotError):
    """Lock contention or changing source data exhausted the retry policy."""


class SnapshotTimeout(SnapshotError):
    """The operation exhausted its cooperative time budget."""


class SnapshotCancelled(SnapshotError):
    """The caller cancelled the snapshot."""


class SnapshotPublishedError(SnapshotError):
    """The verified output is present, but final cleanup or sync failed."""


class SnapshotPolicy(NamedTuple):
    """Time budget, retry delay and optional limits on contention and stalled steps."""

    timeout: float = 120.0
    retry_delay: float = 0.05
    busy_retries: Optional[int] = None
    nonprogress_retries: Optional[int] = None
    retry_initialization: bool = True


class SnapshotResult(NamedTuple):
    """Accepted path, size and validation mode, or None for an allowed limitation."""

    path: Path
    size: int
    check: Optional[str]


def _seconds(value, allow_zero=False):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value) and (value >= 0 if allow_zero else value > 0)
    except OverflowError:
        return False


class Budget:
    """Deadline, cancellation and staging validation policy for one capture."""

    def __init__(self, policy, check, cancel, allow_missing_collation=None):
        if check not in ("quick", "full"):
            raise SnapshotError("Expected quick or full snapshot validation")
        if not isinstance(policy, SnapshotPolicy) or not _seconds(policy.timeout) or not _seconds(policy.retry_delay, allow_zero=True):
            raise SnapshotError("Expected a finite positive timeout and nonnegative retry delay")
        for value in (policy.busy_retries, policy.nonprogress_retries):
            if value is not None and (type(value) is not int or value < 0):
                raise SnapshotError("Retry limits must be nonnegative integers or None")
        if type(policy.retry_initialization) is not bool:
            raise SnapshotError("Initialization retry policy must be a boolean")
        if allow_missing_collation is not None and (not isinstance(allow_missing_collation, str) or not re.fullmatch(r"[A-Za-z0-9_]{1,128}", allow_missing_collation)):
            raise SnapshotError("Expected a collation name with 1 to 128 ASCII letters, digits or underscores")
        self.policy = policy
        self.allow_missing_collation = allow_missing_collation
        self.cancel = cancel
        self.deadline = time.monotonic() + policy.timeout

    def cancelled(self):
        """Whether the caller's cancellation event was set."""
        return self.cancel is not None and self.cancel.is_set()

    def expired(self):
        """Whether the total deadline has elapsed."""
        return time.monotonic() >= self.deadline

    def check(self):
        """Raise the applicable typed interruption."""
        if self.cancelled():
            raise SnapshotCancelled("Snapshot cancelled")
        if self.expired():
            raise SnapshotTimeout("SQLite snapshot reached its time limit")

    def remaining(self):
        """Return the usable budget in seconds, or raise on interruption."""
        self.check()
        return max(0, self.deadline - time.monotonic())

    def retry(self):
        """Wait for contention in short, cancellable intervals."""
        until = min(self.deadline, time.monotonic() + self.policy.retry_delay)
        while True:
            self.check()
            delay = until - time.monotonic()
            if delay <= 0:
                return
            time.sleep(min(delay, 0.05))


class _SignalFlag:
    """A cancellation flag whose signal handler does not acquire a lock."""

    def __init__(self):
        self.stopped = False

    def stop(self, _number, _frame):
        self.stopped = True

    def is_set(self):
        return self.stopped


@contextlib.contextmanager
def signal_cancellation():
    """Forward terminal interrupts into cooperative checks in the current process."""
    cancel = _SignalFlag()
    previous = {}
    try:
        if threading.current_thread() is threading.main_thread():
            for number in (signal.SIGINT, signal.SIGTERM):
                previous[number] = signal.signal(number, cancel.stop)
        yield cancel
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)
