"""Command-line directory manifest creation and verification."""

import argparse
import os
import stat
import sys

from .. import __version__, _process
from .. import _filesystem as filesystem
from . import _manifest as manifest_codec
from . import _models as models
from . import core

NAME = "la-dev-directory-checksums"
SAMPLE = 20


class _Parser(argparse.ArgumentParser):
    """Keep usage errors distinct from complete comparisons with differences."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("allow_abbrev", False)
        super().__init__(*args, **kwargs)

    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(1, "{}: {}\n".format(self.prog, message))


def _parser():
    parser = _Parser(prog=NAME, description="Create and compare portable SHA-256 directory manifests.")
    parser.add_argument("--version", action="version", version="%(prog)s {}".format(__version__))
    commands = parser.add_subparsers(dest="action")
    create = commands.add_parser("create", help="scan a directory and save a new manifest")
    verify = commands.add_parser("verify", help="compare a live directory against a saved manifest")
    compare = commands.add_parser("compare", help="compare two saved manifests offline")
    for command in (create, verify):
        command.add_argument("root", metavar="ROOT")
        command.add_argument("manifest", metavar="MANIFEST")
        command.add_argument("--jobs", metavar="N", type=int, default=1, help="hashing workers (1 to 32, default 1)")
    create.add_argument("--exclude-path", action="append", default=[], metavar="RELPATH", help="exclude this relative path and its descendants")
    create.add_argument("--exclude-dir-name", action="append", default=[], metavar="NAME", help="exclude directories with this exact name at any depth")
    create.add_argument("--replace", action="store_true", help="replace an existing manifest only after a successful scan")
    compare.add_argument("expected", metavar="EXPECTED")
    compare.add_argument("observed", metavar="OBSERVED")
    for command in (verify, compare):
        command.add_argument("--list-differences", action="store_true", help="stream all differences before the final result")
    return parser


def _display(value, stream):
    encoding = stream.encoding or "utf-8"
    return filesystem.escape_display_text(value).encode(encoding, "backslashreplace").decode(encoding)


def _line_writer():
    stream = sys.stdout
    if stream is not sys.__stdout__:
        return print
    fd = stream.fileno()
    if not stat.S_ISFIFO(os.fstat(fd).st_mode):
        return print

    def write(line):
        # A buffered write interrupted on a full pipe can block again at interpreter exit.
        data = memoryview((line + "\n").encode(stream.encoding or "utf-8", stream.errors or "strict"))
        while data:
            written = os.write(fd, data)
            if written == 0:
                raise OSError("Could not write directory checksum output")
            data = data[written:]

    return write


def _difference(value, write_line):
    write_line("{} {}".format(value.kind, _display(value.path, sys.stdout)))


def _create(arguments, write_line):
    with _process.signal_cancellation() as cancel:
        summary = core.create_manifest(
            arguments.root,
            arguments.manifest,
            exclude_paths=[manifest_codec.portable_name(path) for path in arguments.exclude_path],
            exclude_dir_names=[manifest_codec.portable_name(name) for name in arguments.exclude_dir_name],
            jobs=arguments.jobs,
            replace=arguments.replace,
            cancel=cancel,
        )
    try:
        write_line("Manifest saved. Files: {}. Directories: {}. Symlinks: {}. File bytes: {}.".format(*summary))
    except KeyboardInterrupt as error:
        raise models.ChecksumCancelled("Manifest published at {!r}. Output was interrupted".format(arguments.manifest)) from error
    return 0


def _compare(arguments, write_line):
    sample = []

    def observe(value):
        if arguments.list_differences:
            _difference(value, write_line)
        elif len(sample) < SAMPLE:
            sample.append(value)

    if arguments.action == "verify":
        result = core.verify_manifest(arguments.root, arguments.manifest, jobs=arguments.jobs, on_difference=observe)
    else:
        result = core.compare_manifests(arguments.expected, arguments.observed, on_difference=observe)
    for value in sample:
        _difference(value, write_line)
    write_line("Comparison complete. Added: {}. Missing: {}. Changed: {}.".format(*result))
    return 0 if result.matches else 2


def main(argv=None):
    """Run the requested operation and return its documented exit status."""
    parser = _parser()
    arguments = parser.parse_args(argv)
    if arguments.action is None:
        parser.error("select create, verify, or compare")
    try:
        with _process.signal_cancellation(interrupt=True):
            write_line = _line_writer()
            return _create(arguments, write_line) if arguments.action == "create" else _compare(arguments, write_line)
    except (KeyboardInterrupt, models.ChecksumCancelled) as error:
        print("{}: {}".format(NAME, _display(error, sys.stderr) or "interrupted before reporting completion"), file=sys.stderr)
        return 130
    except (models.DirectoryChecksumError, OSError, UnicodeError) as error:
        print("{}: {}".format(NAME, _display(error, sys.stderr)), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
