"""Command-line creation of a standalone SQLite snapshot."""

import argparse
import sys

from .. import __version__, _process
from .. import _filesystem as filesystem
from . import _policy as policy
from . import core

NAME = "la-dev-sqlite-snapshot"


def _display(value, stream):
    encoding = stream.encoding or "utf-8"
    return filesystem.escape_display_text(value).encode(encoding, "backslashreplace").decode(encoding)


def main(argv=None):
    """Parse snapshot paths and return the documented CLI exit status."""
    parser = argparse.ArgumentParser(prog=NAME, description="Create a verified standalone snapshot of one SQLite database.", allow_abbrev=False)
    parser.add_argument("--version", action="version", version="%(prog)s {}".format(__version__))
    parser.add_argument("source", metavar="SOURCE")
    parser.add_argument("output", metavar="OUTPUT")
    parser.add_argument("--timeout", type=float, default=policy.SnapshotPolicy().timeout, metavar="SECONDS", help="cooperative time budget (default 120)")
    parser.add_argument("--check", choices=("quick", "full"), default="quick", help="validation before publication (default quick)")
    args = parser.parse_args(argv)
    if not policy._seconds(args.timeout):
        parser.error("--timeout must be a finite positive number")
    try:
        with _process.signal_cancellation() as cancel:
            result = core.create_snapshot(args.source, args.output, timeout=args.timeout, check=args.check, cancel=cancel)
        print("Saved SQLite snapshot at {} ({} bytes, {} check).".format(_display(result.path, sys.stdout), result.size, result.check))
        return 0
    except (policy.SnapshotCancelled, KeyboardInterrupt) as error:
        print("{}: {}".format(NAME, _display(error, sys.stderr) or "interrupted before reporting completion"), file=sys.stderr)
        return 130
    except (policy.SnapshotBusy, policy.SnapshotTimeout) as error:
        print("{}: {}".format(NAME, _display(error, sys.stderr)), file=sys.stderr)
        return 75
    except (policy.SnapshotError, OSError) as error:
        print("{}: {}".format(NAME, _display(error, sys.stderr)), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
