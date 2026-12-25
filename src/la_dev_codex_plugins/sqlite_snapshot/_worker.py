"""Isolated native capture worker and its private result protocol."""

import json
import pathlib
import subprocess
import sys
from typing import NamedTuple

from .. import _process
from . import _paths as paths
from . import _policy as policy
from . import _sqlite as native

_BOOTSTRAP = """
import importlib.machinery
import os
import sys

class SourceOnly(importlib.machinery.SourceFileLoader):
    def get_code(self, fullname):
        return self.source_to_code(self.get_data(self.path), self.path)

root = sys.argv[1]
sys.path.insert(0, root)
for folder in (root, os.path.join(root, 'la_dev_codex_plugins'), os.path.join(root, 'la_dev_codex_plugins', 'sqlite_snapshot')):
    if os.path.isdir(folder):
        sys.path_importer_cache[folder] = importlib.machinery.FileFinder(folder, (SourceOnly, importlib.machinery.SOURCE_SUFFIXES))

from la_dev_codex_plugins.sqlite_snapshot import _worker
_worker.main()
"""
_ERRORS = {"busy": policy.SnapshotBusy, "timeout": policy.SnapshotTimeout, "cancelled": policy.SnapshotCancelled, "failed": policy.SnapshotError}


class Accepted(NamedTuple):
    """Size, fingerprint and validation result from closed, synced staging."""

    size: int
    fingerprint: tuple
    verified: bool


def run(source, source_identity, staged, staging_identity, check, budget):
    """Capture in an exec'd process, keeping SQLite away from the caller's locks."""
    limits = budget.policy._asdict()
    limits["timeout"] = budget.remaining()
    request = json.dumps(
        {
            "source": str(source.path),
            "source_identity": source_identity,
            "staging": str(staged.path),
            "staging_identity": staging_identity,
            "check": check,
            "limits": limits,
            "allow_missing_collation": budget.allow_missing_collation,
        }
    ).encode("ascii")
    root = pathlib.Path(__file__).absolute().parents[2]
    with subprocess.Popen([sys.executable, "-I", "-B", "-c", _BOOTSTRAP, str(root)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True) as process:
        try:
            while True:
                interval = min(0.05, budget.remaining())
                pending, request = request, None
                try:
                    output, _ = process.communicate(pending, timeout=interval)
                except subprocess.TimeoutExpired:
                    continue
                break
        except BaseException:
            if process.poll() is None:
                _process.stop_process_tree(process)
            raise
        if process.returncode:
            raise policy.SnapshotError("SQLite snapshot worker exited with status {}".format(process.returncode))
    budget.check()
    try:
        result = json.loads(output.decode("ascii"))
        if result.get("status") == "ok":
            state = result["fingerprint"]
            if len(state) == 9 and all(type(value) is int for value in state) and type(result["size"]) is int and state[6] == result["size"] and result["size"] > 0:
                verified = result["verified"]
                if verified is True or (verified is False and budget.allow_missing_collation is not None):
                    return Accepted(result["size"], tuple(state), verified)
            raise ValueError("invalid accepted file identity")
        error_type = _ERRORS[result["status"]]
        message = result["message"]
        if not isinstance(message, str):
            raise ValueError("invalid error message")
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise policy.SnapshotError("SQLite snapshot worker did not report a valid result") from error
    raise error_type(message)


def _capture(request, cancel):
    check = request["check"]
    budget = policy.Budget(policy.SnapshotPolicy(**request["limits"]), check, cancel, request["allow_missing_collation"])
    source_identity = tuple(request["source_identity"])
    staging_identity = tuple(request["staging_identity"])
    with paths.location(request["source"], budget) as reader, paths.location(request["staging"], budget) as staged:
        paths.verify_source(reader, source_identity)
        paths.verify_header(reader, source_identity)
        paths.check_staging(staged, staging_identity, empty=True)
        paths.require_empty_family(staged)
        lib = native.load()
        native.copy(lib, str(reader.path), str(staged.path), budget)
        fingerprint = paths.fingerprint(paths.check_staging(staged, staging_identity))
        paths.clear_closed_staging_shm(staged)
        verified = native.verify(lib, str(staged.path), check, budget)
        paths.clear_closed_staging_shm(staged)
        size = paths.sync_staging(staged, staging_identity)
        if paths.fingerprint(paths.check_staging(staged, staging_identity)) != fingerprint:
            raise policy.SnapshotError("Staged database changed during validation")
        paths.verify_source(reader, source_identity)
        budget.check()
        return {"status": "ok", "size": size, "fingerprint": fingerprint, "verified": verified}


def main():
    """Capture only into staging; publication belongs to the calling process."""
    with _process.signal_cancellation() as cancel:
        try:
            result = _capture(json.load(sys.stdin), cancel)
        except (policy.SnapshotError, OSError, UnicodeError, NotImplementedError) as error:
            status = next((name for name, kind in _ERRORS.items() if isinstance(error, kind)), "failed")
            result = {"status": status, "message": str(error)}
        print(json.dumps(result, ensure_ascii=True))
