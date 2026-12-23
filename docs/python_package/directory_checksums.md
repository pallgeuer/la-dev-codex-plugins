# Directory checksum manifests

Use `la-dev-directory-checksums` to record a directory tree, verify its current contents against an accepted baseline, or compare two saved baselines on a machine that has neither tree. It is an optional command in the `la-dev-codex-plugins` Python distribution. Use a package version that includes the command. With uv available, you can invoke a published version with `uvx --from la-dev-codex-plugins==VERSION la-dev-directory-checksums`, substituting the qualified release version. It runs with Python 3.6+ and the standard library on Ubuntu 18.04+ and macOS 14+.

## Create and check a baseline

```bash
la-dev-directory-checksums create ./project ../project.jsonl.gz --exclude-dir-name .git
la-dev-directory-checksums verify ./project ../project.jsonl.gz --jobs 2
la-dev-directory-checksums compare ../project.jsonl.gz ../later.jsonl.gz --list-differences
```

- Choose an existing output directory outside the scanned tree. Use a new filename to retain the previous observation. `create --replace` can replace a complete portable manifest in an unchanged, owned, single-link regular file with mode `0600`. Keep the manifest directory under trusted control and review any inherited access rules on it. New manifests are created with Unix mode `0600`.
- Repeat `--exclude-path RELPATH` to exclude exact relative paths and their descendants, or `--exclude-dir-name NAME` to skip real directories with that basename at any depth. The selections are literal, case-sensitive strings. Use relative paths without a trailing slash, or supply a directory basename separately. Verification uses the saved selections. Saved-manifest comparison requires the same selections on both sides.
- Creation and live verification use one hashing worker by default. Choose up to 32 with `--jobs`. When traversal leaves a directory, the scanner finishes pending hashes before rechecking that directory. Trees with few files per directory may use fewer workers. One directory descriptor and sorted name list are kept per active ancestor, plus a bounded queue of hashing work. Very deep trees need enough open descriptors, and wide directories need memory for sorting.
- Verification and comparison show added, missing, and changed counts with up to 20 sample paths. `--list-differences` streams every added, missing, or changed path. Treat streamed paths as provisional until the command reports completion. Exit `0` means a manifest was saved or the comparison matched. Exit `2` means a complete comparison found differences. Exit `1` means the request was invalid or the result was incomplete, and exit `130` means an interruption.

## Understand what the result covers

A manifest contains relative paths of regular files, directories including empty ones, and symlinks. Files carry their SHA-256 digest and size. Symlinks carry literal targets, including dangling or absolute targets, without following them. Relative paths and targets use UTF-8 decoded from filesystem bytes, with undecodable bytes escaped. The scanner preserves those bytes across Python filesystem locales. Distinct hardlink paths are read separately. The comparison covers file contents, directory entries, and symlink targets. It omits permissions, ownership, ACLs, timestamps, and hardlink topology.

Scanning opens entries relative to pinned directories, rejects special files and changes of filesystem device, and detects observed changes during inspection. Keep the tree stable for a useful result. A scan observes entries over time. Its success cannot establish that the whole live tree existed in that state at any one instant. A difference may be an intended edit. The command performs no dataset repair, copy, or deletion.

The manifest is versioned, ASCII-escaped gzip JSON Lines. Its header records exclusion rules, each entry has a relative path, and the footer records totals. Ordering compares path components case-sensitively. Record contents are deterministic for the same observations and rules. Names are compared literally across filesystems, including differences in Unicode normalization. Escaped surrogate characters can preserve undecodable POSIX filename bytes and may require a compatible decoder. Counts and sizes are nonnegative decimal integers with at most 32 digits. The reader accepts gzip padding and empty members that add no uncompressed data. Manifests carry no absolute root, host, or timestamps. They are integrity baselines, with authenticity dependent on how the baseline was obtained and kept.

Creation stages one private file beside the requested output and checks the completed manifest before publication. Replacement checks the destination again immediately before the atomic rename. Portable POSIX operations leave a small check-to-rename interval for concurrent changes by other programs. SIGINT and SIGTERM can interrupt comparison, including output to a slow consumer. Manifest creation handles both signals cooperatively, so a blocked filesystem call can delay interruption. A failure or interruption before publication preserves any existing manifest. The command identifies an output that became visible before the interruption or a subsequent cleanup or directory sync failure. After the last cancellation check, successful cleanup and sync complete the publication even if a signal arrives during those steps. An uncatchable termination or failed cleanup can leave a `.la-dev-directory-checksums-*.pending` file. Inspect its ownership and ensure its creating process has exited before removing it.

## Python API

```python
from la_dev_codex_plugins import directory_checksums

summary = directory_checksums.create_manifest(
    "project", "project.jsonl.gz", exclude_dir_names=(".git",), jobs=2
)
result = directory_checksums.verify_manifest("project", "project.jsonl.gz")
if not result.matches:
    print(result.added, result.missing, result.changed)
```

`create_manifest` accepts exclusions as canonical Unicode or text containing POSIX byte escapes, such as a name returned by `os.listdir()` under an ASCII filesystem locale. It returns a `ManifestSummary` with file, directory, symlink, and logical byte counts. `verify_manifest` and `compare_manifests(expected, observed)` return a `ComparisonResult`. Pass `on_difference` to receive each `Difference` with its classification, path, and available expected and observed records. Callbacks are provisional until completion. All operations accept an optional `threading.Event` as `cancel`. An incomplete operation raises `DirectoryChecksumError`, with cooperative cancellation reported as its subclass `ChecksumCancelled`.

### Streams

- `stream_manifest(root, output, ..., on_progress=None, cancel=None)` uses the ordinary scanner and writes the portable gzip format to a binary stream such as a pipe. Use `create_manifest` for direct writes to regular files. Keep output outside the scanned tree. The stream check can only detect regular files that expose a descriptor, and cannot undo truncation from an earlier open. Optional progress callbacks run on the calling thread, receive measured bytes read and completed regular files, and may expose the last observed relative path.
- `write_manifest_entries(output, entries, ...)` encodes and validates an iterable of already observed, ordered manifest records. Supply each entry as a dictionary with the portable entry fields. Equivalent dictionaries can produce different compressed bytes if their field order differs. Supply the intended exclusions explicitly. This operation does not scan a directory or certify record provenance.
- `inspect_manifest_stream(source, on_entry=None, cancel=None)` validates through the completion footer and returns exclusion rules and totals. `compare_manifest_streams(expected, observed, on_difference=None, cancel=None)` compares two complete streams with matching exclusions. Both accept blocking sequential binary input, including a pipe. Exclusion paths are returned in manifest order.

The caller owns the streams and transport. Each input must deliver EOF after one manifest. Close the pipe writer, half-close the socket, or give the reader a bounded stream. The writers flush on success but leave the output open. They accept blocking binary sinks with standard `write` and `flush` methods. Output and callbacks are provisional until the operation completes. A receiver must also check its transport's independently reported result before publishing a baseline or accepting a comparison. Cancellation is cooperative and cannot interrupt a blocking read or write supplied by the caller. Use the existing path-based APIs when a local operation also needs guarded file publication.
