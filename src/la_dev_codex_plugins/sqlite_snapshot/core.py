"""Public standalone and caller-owned staging snapshot operations."""

import functools
import os
import stat

from . import _paths as paths
from . import _policy as policy
from . import _worker as worker

_DEFAULT_LIMITS = policy.SnapshotPolicy()


def _operation(function):
    @functools.wraps(function)
    def run(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except (OSError, UnicodeError, NotImplementedError) as error:
            raise policy.SnapshotError(str(error)) from error

    return run


def _capture(source, source_identity, staged, staging_identity, check, budget):
    paths.require_distinct(source, staged)
    paths.check_staging(staged, staging_identity, empty=True)
    paths.require_empty_family(staged)
    paths.verify_source(source, source_identity)
    accepted = worker.run(source, source_identity, staged, staging_identity, check, budget)
    paths.verify_source(source, source_identity)
    _check_accepted(staged, staging_identity, accepted)
    budget.check()
    return accepted


def _check_accepted(staged, identity, accepted):
    paths.require_empty_family(staged)
    if paths.fingerprint(paths.check_staging(staged, identity)) != accepted.fingerprint:
        raise policy.SnapshotError("Staged database changed after validation")


@_operation
def create_snapshot(source, output, *, timeout=120.0, check="quick", cancel=None):
    """Create and verify a new standalone SQLite file before publishing it.

    The output family must be absent. cancel may be a threading.Event.
    """
    budget = policy.Budget(policy.SnapshotPolicy(timeout=timeout), check, cancel)
    with paths.location(source, budget) as reader, paths.location(output, budget) as target:
        original = paths.source_identity(reader)
        paths.require_distinct(reader, target)
        paths.require_empty_family(target, main=True)
        budget.check()
        publication = paths.Publication(target)
        with paths.private_stage(target, publication) as (staged, seeded):
            accepted = _capture(reader, original, staged, seeded, check, budget)
            paths.verify_source(reader, original)
            paths.require_empty_family(target, main=True)
            _check_accepted(staged, seeded, accepted)
            budget.check()
            publication.publish(staged)
        return policy.SnapshotResult(target.path, accepted.size, check)


@_operation
def capture_into_empty(source, staging, *, expected_identity, limits=_DEFAULT_LIMITS, check="quick", cancel=None, allow_missing_collation=None):
    """Capture into a caller-owned empty 0600 file in a private directory.

    The caller supplies its (device, inode), owns cleanup on failure, and
    publishes the file only after this function returns successfully.
    If validation preparation reports the exact name in allow_missing_collation,
    the accepted copy has result.check set to None.
    """
    budget = policy.Budget(limits, check, cancel, allow_missing_collation)
    if not isinstance(expected_identity, (tuple, list)) or len(expected_identity) != 2 or any(type(value) is not int or value < 0 for value in expected_identity):
        raise policy.SnapshotError("Expected the staging device and inode as two nonnegative integers")
    seeded = tuple(expected_identity)
    with paths.location(source, budget) as reader, paths.location(staging, budget) as staged:
        original = paths.source_identity(reader)
        parent = os.fstat(staged.fd)
        if parent.st_uid != os.getuid() or stat.S_IMODE(parent.st_mode) != 0o700:
            raise policy.SnapshotError("Caller staging directory must be owned and mode 0700")
        budget.check()
        accepted = _capture(reader, original, staged, seeded, check, budget)
        return policy.SnapshotResult(staged.path, accepted.size, check if accepted.verified else None)
