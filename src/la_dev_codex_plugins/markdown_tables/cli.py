"""Command-line interface for formatting Markdown tables and sorting their rows."""

import argparse
import collections
import pathlib
import sys

from .. import __version__
from .. import _filesystem as filesystem
from . import files, formatter, models, row_order, selection

_PREFIX = "la-dev-markdown-tables:"


def _display_path(path, repository):
    return filesystem.escape_display_text(selection._path_text(path, repository))


def _diagnostic(path, line_number, message, repository):
    display = _display_path(path, repository)
    display_message = filesystem.escape_display_text(message)
    if line_number is None:
        return "{} {}: {}".format(_PREFIX, display, display_message)
    return "{} {}:{}: {}".format(_PREFIX, display, line_number, display_message)


def _sort_spec(value):
    header, separator, settings = value.rpartition("=")
    if not separator:
        header, settings = value, "text"
    mode, direction_separator, direction = settings.partition(":")
    header = header.strip(" \t")
    if not header:
        raise argparse.ArgumentTypeError("Expected a nonempty sort header")
    if mode not in row_order.MODES:
        raise argparse.ArgumentTypeError("Unknown sort mode {!r}. Choose {}".format(mode, ", ".join(row_order.MODES)))
    if direction_separator and direction not in {"asc", "desc"}:
        raise argparse.ArgumentTypeError("Expected asc or desc for sort direction")
    return row_order.SortKey(header, mode, direction == "desc")


def _sort_tables(paths, specs, check):
    ordered = []
    seen = set()
    by_inode = collections.defaultdict(list)
    try:
        for path in paths:
            selected = files.resolve_sort_target(path)
            if selected in seen:
                continue
            seen.add(selected)
            prepared = files.prepare_sort(selected, specs)
            if prepared.original != prepared.ordered:
                ordered.append(prepared)
                by_inode[_file_identity(prepared)].append(prepared)
        if not check:
            for group in by_inode.values():
                if len(group) > 1:
                    files.check_distinct_sort_targets(group)
            for prepared in ordered:
                files.check_sort_write_permissions(prepared)
        replaced_links = collections.Counter()
        for prepared in ordered:
            selected = prepared.path
            if check:
                print(_diagnostic(selected, None, "Sort Markdown table rows", None), file=sys.stderr)
            else:
                identity = _file_identity(prepared)
                files.write_sort(prepared, replaced_links[identity])
                replaced_links[identity] += 1
                print("Sorted Markdown table rows: {}".format(_display_path(selected, None)))
    except models.MarkdownTableError as exc:
        if exc.path is None:
            print("{} {}".format(_PREFIX, filesystem.escape_display_text(exc)), file=sys.stderr)
        else:
            print(_diagnostic(pathlib.Path(exc.path), exc.line_number, exc.message, None), file=sys.stderr)
        return 2
    return 1 if check and ordered else 0


def _file_identity(prepared):
    return prepared.metadata.st_dev, prepared.metadata.st_ino


def main(argv=None):
    """Format or sort selected Markdown files and return a CLI status."""
    argument_parser = argparse.ArgumentParser(prog="la-dev-markdown-tables", description="Format Markdown pipe tables to a canonical style or sort their rows.")
    argument_parser.add_argument("--check", action="store_true", help="Report required changes without writing files.")
    argument_parser.add_argument(
        "--sort-by",
        action="append",
        type=_sort_spec,
        metavar="HEADER[=MODE[:asc|desc]]",
        help="Sort tables in explicitly named Markdown files. Repeat for tie-breakers. Modes: {}. Default: text:asc.".format(", ".join(row_order.MODES)),
    )
    argument_parser.add_argument("--write", action="store_true", help="Write changes in row sorting mode.")
    argument_parser.add_argument("--include-untracked", action="store_true", help="Include untracked, nonignored Markdown during Git discovery.")
    exclusion_group = argument_parser.add_mutually_exclusive_group()
    exclusion_group.add_argument("--exclude", action="append", default=[], metavar="REGEX", help="Exclude matching paths; repeat to add patterns.")
    exclusion_group.add_argument("--no-exclude", action="store_true", help="Disable all configured exclusion filtering.")
    configuration_group = argument_parser.add_mutually_exclusive_group()
    configuration_group.add_argument("--config", type=pathlib.Path, metavar="PATH", help="Use this configuration instead of the Git-root default.")
    configuration_group.add_argument("--no-config", action="store_true", help="Do not load Markdown-table configuration.")
    argument_parser.add_argument("--version", action="version", version="%(prog)s {}".format(__version__))
    argument_parser.add_argument("paths", metavar="PATH", nargs="*", help="Files or Git-scoped directories; defaults to tracked Markdown files.")
    arguments = argument_parser.parse_args(argv)
    if arguments.sort_by:
        if arguments.check == arguments.write or not arguments.paths or any(pathlib.Path(path).suffix.lower() not in {".md", ".markdown"} for path in arguments.paths):
            argument_parser.error("--sort-by requires explicit Markdown files and exactly one of --check or --write")
        if arguments.include_untracked or arguments.exclude or arguments.no_exclude or arguments.config is not None or arguments.no_config:
            argument_parser.error("--sort-by does not use Git discovery, exclusions, or configuration")
        if len({spec.header for spec in arguments.sort_by}) != len(arguments.sort_by):
            argument_parser.error("--sort-by requires distinct sort headers")
        return _sort_tables(arguments.paths, arguments.sort_by, arguments.check)
    if arguments.write:
        argument_parser.error("--write requires --sort-by")
    if arguments.no_exclude and (arguments.config is not None or arguments.no_config):
        argument_parser.error("--no-exclude cannot be combined with --config or --no-config")

    try:
        selection_result = selection._select_markdown_paths(
            paths=[pathlib.Path(path) for path in arguments.paths],
            include_untracked=arguments.include_untracked,
            exclude=arguments.exclude,
            config_path=arguments.config,
            use_config=not arguments.no_config,
            apply_excludes=not arguments.no_exclude,
            collect_input_errors=True,
        )
    except models.MarkdownTableError as exc:
        print("{} {}".format(_PREFIX, filesystem.escape_display_text(exc)), file=sys.stderr)
        return 2

    changed = False
    failed = bool(selection_result.input_errors)
    for error in selection_result.input_errors:
        print(_diagnostic(pathlib.Path(error.path), error.line_number, error.message, selection_result.repository), file=sys.stderr)
    for path in selection_result.paths:
        try:
            result = files.format_markdown_tables_file(path, check=arguments.check)
        except models.MarkdownTableError as exc:
            print(_diagnostic(path, exc.line_number, exc.message, selection_result.repository), file=sys.stderr)
            failed = True
            continue
        if result.changed:
            changed = True
            if not arguments.check:
                print("Formatted Markdown tables: {}".format(_display_path(path, selection_result.repository)))
        if result.issues:
            failed = True
        diagnostics = (
            tuple((issue.line_number, issue.message) for issue in formatter._ordered_result_issues(result)) if arguments.check else tuple((issue.line_number, issue.message) for issue in result.issues)
        )
        for line_number, message in diagnostics:
            print(_diagnostic(path, line_number, message, selection_result.repository), file=sys.stderr)

    if failed:
        return 2
    if arguments.check and changed:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
