# SQLite snapshots

Use `la-dev-sqlite-snapshot` to make a coherent, verified copy of one SQLite database file, including committed transactions in its write-ahead log. The tool uses the SQLite Online Backup API through the system SQLite library. It supports Python 3.6+ with native SQLite 3.22+ on Ubuntu 18.04+ and macOS 14+.

## Make a copy

```bash
la-dev-sqlite-snapshot source.sqlite snapshot.sqlite
la-dev-sqlite-snapshot source.sqlite recovery.sqlite --timeout 180 --check full
```

Use a package release that includes the command. With uv available, use `uvx --from la-dev-codex-plugins==VERSION la-dev-sqlite-snapshot`, substituting the qualified release version.

- Pick a new output filename in an existing, trusted directory with space for the staged database and its SQLite scratch. When the source and output share a directory, give them distinct basenames even after case folding and Unicode normalization. The destination filesystem must support hard links for atomic publication. The command refuses an existing output or observed SQLite sidecars. Keep exclusive control of the output basename and its sidecars for the duration of capture.
- The source database is opened read-only. SQLite can still lock the source and use or create its normal WAL coordination files. For an active WAL database, native SQLite must have access to the sidecars it needs. Keep the source in its ordinary environment while it is being copied. The tool never requests a source journal-mode change or checkpoint.
- The result is a mode-`0600` standalone file in rollback-journal mode. Keep it private and use a separate location to test a restore. The tool always reopens the staged copy read-only. The default `--check quick` checks database structure. `--check full` also checks index contents and uniqueness, with additional cost on large databases.
- The default time budget is 120 seconds. SQLite can restart copying after concurrent commits. The tool retries briefly on lock contention within the budget and checks cancellation during copy and validation. A blocked native filesystem call can delay interruption.
- Exit `0` means the output was verified and published. Exit `1` means an operational or validation failure, including a reported publication, cleanup or sync error. Exit `2` means a usage error, exit `75` means retryable contention or a time limit, and exit `130` means interruption. An interruption during final cleanup or directory sync can leave a published snapshot. The diagnostic identifies that output.

Some versions of Apple's system SQLite return `SQLITE_CANTOPEN` (code 14) when a read-only connection first reads a closed WAL-mode database with neither sidecar present, even in a writable directory. The snapshot reports a capture failure and leaves the requested output absent. The missing-collation option applies only after capture succeeds. [Independent macOS reproduction](https://github.com/oven-sh/bun/issues/45171)

The tool opens literal file paths, checks for movement or replacement before publication, and refuses final symlinks, special files, and multiply linked source databases or WAL indexes. SQLite opens databases by pathname. Use trusted source and output directories. Another program can still change entries between the last check and publication. On failure before publication, the requested output stays absent and the tool attempts to remove its owned staging. Uncatchable termination can leave a private `.la-dev-sqlite-snapshot-*` staging directory beside the requested output. Check that the operation has ended and inspect ownership before removing it.

Native capture runs in an isolated Python worker to preserve the calling process's SQLite locks. A snapshot represents one database's committed contents. It does not take a joint snapshot of several databases, discover applications, or update backup policy. SQLite may change the output's file representation when putting it into standalone form. Verify restores by inspecting the contents.

[SQLite Online Backup API](https://www.sqlite.org/c3ref/backup_finish.html), [SQLite WAL and read-only access](https://www.sqlite.org/wal.html#read_only_databases), [SQLite validation pragmas](https://www.sqlite.org/pragma.html#pragma_quick_check)

## Python API

```python
from la_dev_codex_plugins import sqlite_snapshot

result = sqlite_snapshot.create_snapshot(
    "source.sqlite", "snapshot.sqlite", timeout=120, check="quick"
)
```

`create_snapshot` returns the accepted path, file size, and check as a `SnapshotResult`. Pass a `threading.Event` as `cancel` for cooperative cancellation. The `SnapshotError` subclasses distinguish contention, timeout, cancellation, and a failure after successful publication.

A caller with its own publication transaction can use `capture_into_empty`. Give it a new, empty, single-link mode-`0600` file in a mode-`0700` directory owned by the caller, with the expected device and inode. It uses the same native capture and validation engine. The caller owns cleanup on failure and safe publication on success. A `SnapshotPolicy` can set the timeout, retry delay and optional limits on busy retries and observed non-progress. A caller can disable retries at backup initialization while retaining its limit for copy steps.

For a database with a known application-defined collation, a staging caller may pass `allow_missing_collation="exact_name"` to `capture_into_empty`. The name must contain 1 to 128 ASCII letters, digits or underscores and match the spelling and case reported by SQLite. After a successful copy and rollback-mode reopen, a matching error during integrity-check preparation yields a result with `check is None`. SQLite reports the first missing collation it encounters, so this result leaves additional missing collations and integrity errors unknown. Keep it separate from validated copies and recheck it with the application's collations before relying on its integrity. Other observed errors still raise. The standalone command and `create_snapshot` always require successful validation.
