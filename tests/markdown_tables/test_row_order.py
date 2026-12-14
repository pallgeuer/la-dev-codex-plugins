"""Verify opt-in Markdown table row sorting."""

import os
import stat

import pytest

from la_dev_codex_plugins.markdown_tables import cli, files, models, row_order

WORKSPACE_KEYS = ["--sort-by", "Path=workspace-path"]
HEADER = "| Path | Purpose | Management, sync and backup | Reference |\n| --- | --- | --- | --- |\n"
ROWS = (
    "| `host:/Shared Data/z` | Remote file | Managed | [Note](doc.md) |\n"
    "| `./Alpha{a,b}/`, `~/Data/other` | Local pattern | Managed | [Note](doc.md) |\n"
    "| `./alpha{a,b}/` | Equal casefolded key | Managed | [Note](doc.md) |\n"
    "| `<base>/a\\|b*` | Escaped pipe | Managed | [Note](doc.md) |\n"
)


def test_sort_check_write_and_idempotence(tmp_path):
    path = tmp_path / "workspace.md"
    intro = "# Inventory\r\n\r\n"
    unrelated = "\n| Other | Columns |\n| --- | --- |\n| z | a |\n| a | z |\n"
    lines = ROWS.splitlines(keepends=True)
    original = intro + HEADER + ROWS + unrelated
    expected = intro + HEADER + "".join(lines[index] for index in (1, 2, 3, 0)) + unrelated
    path.write_bytes(original.encode())
    arguments = [*WORKSPACE_KEYS, str(path)]
    assert cli.main([*arguments, "--check"]) == 1
    assert path.read_bytes() == original.encode()
    assert cli.main([*arguments, "--write"]) == 0
    assert path.read_bytes() == expected.encode()
    assert cli.main([*arguments, "--check"]) == 0


@pytest.mark.parametrize("row", ["| `./raw|pipe` | note | managed | reference |\n", "| `./missing` | note | managed |\n", "| free-form path | note | managed | reference |\n"])
def test_malformed_inventory_prevents_writes(tmp_path, row):
    valid = tmp_path / "workspace.md"
    invalid = tmp_path / "invalid.md"
    valid.write_text(HEADER + ROWS)
    invalid.write_text(HEADER + row)
    assert cli.main([*WORKSPACE_KEYS, "--write", str(valid), str(invalid)]) == 2
    assert valid.read_text() == HEADER + ROWS
    assert invalid.read_text() == HEADER + row


def test_sort_refuses_intervening_edit(tmp_path):
    path = tmp_path / "workspace.md"
    path.write_text(HEADER + ROWS)
    prepared = files.prepare_sort(path, [row_order.SortKey("Path", "workspace-path", False)])
    changed = "# Added by another editor\n\n" + path.read_text()
    path.write_text(changed)
    with pytest.raises(models.MarkdownTableError):
        files.write_sort(prepared)
    assert path.read_text() == changed


def test_sort_requires_explicit_mode_and_files():
    with pytest.raises(SystemExit) as exc:
        cli.main([*WORKSPACE_KEYS, "--check"])
    assert exc.value.code == 2


def test_sort_uses_filesystem_traversal_and_shared_entry_once(tmp_path):
    root = tmp_path / "actual"
    (root / "sub").mkdir(parents=True)
    selected = root / "inventory.md"
    sibling = tmp_path / selected.name
    for path in (selected, sibling):
        path.write_text(HEADER + ROWS)
    alias = tmp_path / "link"
    alias.symlink_to(root / "sub")
    through_alias = alias / ".." / selected.name
    assert cli.main([*WORKSPACE_KEYS, "--write", str(through_alias), str(selected)]) == 0
    assert cli.main([*WORKSPACE_KEYS, "--check", str(selected)]) == 0
    assert sibling.read_text() == HEADER + ROWS
    assert cli.main([*WORKSPACE_KEYS, "--write", str(tmp_path / "missing" / ".." / sibling.name)]) == 2
    assert sibling.read_text() == HEADER + ROWS


def test_sort_refuses_final_symlinks_and_treats_hardlinks_as_separate_entries(tmp_path):
    path = tmp_path / "inventory.md"
    hardlink = tmp_path / "hardlink.md"
    symlink = tmp_path / "symlink.md"
    path.write_text(HEADER + ROWS)
    os.link(str(path), str(hardlink))
    symlink.symlink_to(path)
    assert cli.main([*WORKSPACE_KEYS, "--write", str(symlink)]) == 2
    assert path.read_text() == HEADER + ROWS
    assert cli.main([*WORKSPACE_KEYS, "--write", str(path), str(hardlink)]) == 0
    assert cli.main([*WORKSPACE_KEYS, "--check", str(path), str(hardlink)]) == 0


def test_sort_rejects_case_aliases_before_any_write(tmp_path, monkeypatch):
    earlier = tmp_path / "earlier.md"
    original = tmp_path / "inventory.md"
    alias = original.with_name("Inventory.md")
    for path in (earlier, original):
        path.write_text(HEADER + ROWS)
    if not alias.exists():
        prepare_sort = files.prepare_sort

        def prepare_case_alias(path, specs):
            if path == alias:
                return prepare_sort(original, specs)._replace(path=alias)
            return prepare_sort(path, specs)

        monkeypatch.setattr(files, "prepare_sort", prepare_case_alias)

    assert cli.main([*WORKSPACE_KEYS, "--write", str(earlier), str(original), str(alias)]) == 2
    for path in (earlier, original):
        assert path.read_text() == HEADER + ROWS


def test_sort_checks_access_acl_before_any_write_and_before_replacement(tmp_path, monkeypatch):
    earlier = tmp_path / "earlier.md"
    protected = tmp_path / "protected.md"
    for path in (earlier, protected):
        path.write_text(HEADER + ROWS)
    keys = [row_order.SortKey("Path", "workspace-path", False)]
    prepared = files.prepare_sort(protected, keys)
    monkeypatch.setattr(files.os, "listxattr", lambda path, **_kwargs: ["system.posix_acl_access"] if path == protected else [], raising=False)

    assert cli.main([*WORKSPACE_KEYS, "--write", str(earlier), str(protected)]) == 2
    with pytest.raises(models.MarkdownTableError):
        files.write_sort(prepared)
    for path in (earlier, protected):
        assert path.read_text() == HEADER + ROWS


def test_sort_preserves_intervening_mode_change(tmp_path):
    path = tmp_path / "workspace.md"
    path.write_text(HEADER + ROWS)
    path.chmod(0o644)
    prepared = files.prepare_sort(path, [row_order.SortKey("Path", "workspace-path", False)])
    path.chmod(0o600)
    with pytest.raises(models.MarkdownTableError):
        files.write_sort(prepared)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert path.read_text() == HEADER + ROWS


def test_sort_checks_the_path_again_after_reading(tmp_path, monkeypatch):
    path = tmp_path / "workspace.md"
    path.write_text(HEADER + ROWS)
    prepared = files.prepare_sort(path, [row_order.SortKey("Path", "workspace-path", False)])
    replacement = tmp_path / "editor-output.md"
    replacement.write_text("# Another editor's replacement\n")
    original_read = files._read_text

    def replace_after_read(selected):
        snapshot = original_read(selected)
        replacement.replace(selected)
        return snapshot

    monkeypatch.setattr(files, "_read_text", replace_after_read)
    with pytest.raises(models.MarkdownTableError):
        files.write_sort(prepared)
    assert path.read_text() == "# Another editor's replacement\n"


def test_sort_checks_ctime_after_reread_even_if_edit_preserves_size_and_mtime(tmp_path, monkeypatch):
    path = tmp_path / "workspace.md"
    source = HEADER + ROWS
    changed = source.replace("Remote file", "Remote note")
    path.write_text(source)
    prepared = files.prepare_sort(path, [row_order.SortKey("Path", "workspace-path", False)])
    original_read = files._read_text

    def edit_after_read(selected):
        snapshot = original_read(selected)
        path.write_text(changed)
        os.utime(path, ns=(prepared.metadata.st_atime_ns, prepared.metadata.st_mtime_ns))
        return snapshot

    monkeypatch.setattr(files, "_read_text", edit_after_read)
    with pytest.raises(models.MarkdownTableError):
        files.write_sort(prepared)
    assert path.read_text() == changed


@pytest.mark.parametrize("slashes", [1, 2, 3, 4])
def test_sort_preserves_gfm_pipe_escapes(tmp_path, slashes):
    path = tmp_path / "workspace.md"
    escaped = "| `./z" + "\\" * slashes + "|part` | note | managed | reference |\n"
    earlier = ROWS.splitlines(keepends=True)[1]
    path.write_text(HEADER + escaped + earlier)
    assert cli.main([*WORKSPACE_KEYS, "--write", str(path)]) == 0
    assert path.read_text() == HEADER + earlier + escaped


@pytest.mark.parametrize("ambiguous", ["- list item\n" + HEADER + ROWS, HEADER + ROWS + "`./pipe-less`\n" + ROWS, HEADER.replace("| Path |", "| **Path** |") + ROWS])
def test_sort_rejects_ambiguous_inventory(tmp_path, ambiguous):
    path = tmp_path / "inventory.md"
    path.write_text(ambiguous)
    assert cli.main([*WORKSPACE_KEYS, "--check", str(path)]) == 2
    assert cli.main([*WORKSPACE_KEYS, "--write", str(path)]) == 2
    assert path.read_text() == ambiguous


def test_sort_leaves_unrelated_malformed_tables_alone(tmp_path):
    path = tmp_path / "workspace.md"
    unrelated = "\n| A | B |\n| --- | --- |\n| a | b | c |\n"
    examples = "\n> " + HEADER.replace("\n", "\n> ").rstrip("> ") + "\n"
    examples += "\n- Example\n\n  " + (HEADER + ROWS).replace("\n", "\n  ").rstrip(" ") + "\n"
    examples += "\n\x60\x60\x60md\n" + HEADER + ROWS + "\x60\x60\x60\n"
    path.write_text(HEADER + ROWS + unrelated + examples)
    assert cli.main([*WORKSPACE_KEYS, "--write", str(path)]) == 0
    assert path.read_text().endswith(unrelated + examples)


def test_sort_multiple_tables_by_number_then_natural(tmp_path):
    file = tmp_path / "report.markdown"
    header = "Name | Priority | Note\r\n--- | ---: | ---\r\n"
    entries = ("item10 | 2 | first equal priority", "item2 | \x602.0\x60 | tie-breaker", "ITEM02 | +2e0 | stable tie", "item1 | | blank", "item9 | -.5 | negative")
    endings = ("\n", "\r", "\r\n", "\n", "\n")
    unrelated = "\nName | Note\n--- | ---\nz | a\na | z | extra\n\n"

    def report(order):
        body = "".join(entries[index] + ending for index, ending in zip(order, endings))
        return header + body + unrelated + "| Priority | Name |\n| --- | --- |\n| 2 | z |\n| 10 | a |\n"

    original = report(range(len(entries)))
    file.write_bytes(original.encode())
    arguments = ["--sort-by", "Priority=number:desc", "--sort-by", "Name=natural", str(file)]
    assert cli.main([*arguments, "--check"]) == 1
    assert file.read_bytes() == original.encode()
    assert cli.main([*arguments, "--write"]) == 0
    expected = report((1, 2, 0, 4, 3)).replace("| 2 | z |\n| 10 | a |", "| 10 | a |\n| 2 | z |")
    assert file.read_bytes() == expected.encode()
    assert cli.main([*arguments, "--check"]) == 0


@pytest.mark.parametrize(
    ("mode", "descending", "cells", "expected"),
    [
        ("text", False, ("beta", "Alpha", "ALPHA", ""), (3, 1, 2, 0)),
        ("exact", True, ("beta", "Alpha", "ALPHA", ""), (0, 1, 2, 3)),
        ("text", False, ("alpha", "\x60 beta \x60", "**zed**", "\x60a\x60 \x60b\x60"), (2, 3, 0, 1)),
        ("natural", False, ("part" + "9" * 5000, "part20", "part2", "part02"), (2, 3, 1, 0)),
        ("number", False, ("0", " \x60-1.6e2\x60 ", "", "+20."), (1, 0, 3, 2)),
        ("date", False, ("", "2024-02-29", "2024-02-01", " \x602024-02-29\x60 "), (2, 1, 3, 0)),
        ("date", True, ("", "2024-02-29", "2024-02-01", " \x602024-02-29\x60 "), (1, 3, 2, 0)),
    ],
)
def test_sort_modes(mode, descending, cells, expected):
    header = "| Value | Position |\n| --- | --- |\n"
    rows = tuple("| {} | {} |\n".format(cell, index) for index, cell in enumerate(cells))
    result = row_order.sort_tables(header + "".join(rows), "report.md", [row_order.SortKey("Value", mode, descending)])
    assert result == header + "".join(rows[index] for index in expected)


def test_sort_matches_trimmed_header_with_escaped_pipe_and_equals(tmp_path):
    file = tmp_path / "report.md"
    file.write_text("| A\\|B = C |\n| --- |\n| z |\n| a |\n")
    assert cli.main(["--sort-by", "A|B = C=text", "--write", str(file)]) == 0
    assert file.read_text().endswith("| a |\n| z |\n")


@pytest.mark.parametrize("delimiter", ["| ---", "--- |", ":-"])
def test_sort_single_column_with_one_outer_pipe(delimiter):
    header = "| Value\n{}\n".format(delimiter)
    result = row_order.sort_tables(header + "| z\n| a\n", "report.md", [row_order.SortKey("Value", "text", False)])
    assert result == header + "| a\n| z\n"


@pytest.mark.parametrize(
    "prefix",
    [
        "| Value |\n---\n| z |\n| a |\n",
        "Use | Value | as a label.\n",
        "Value | Other\n",
        "-\n  | Value |\n  | --- |\n  | z |\n  | a |\n",
        "<pre>\n    whitespace\n| Value |\n| --- |\n| z |\n| a |\n</pre>\n",
        "<div>\n    whitespace\n\n</div>\n",
        "<div>\n    whitespace\n| Value |\n| --- |\n| z |\n| a |\n</div>\n",
    ],
)
def test_sort_preserves_prose_headings_and_non_top_level_tables(prefix):
    header = "| Value |\n| --- |\n"
    result = row_order.sort_tables(prefix + "\n" + header + "| z |\n| a |\n", "report.md", [row_order.SortKey("Value", "text", False)])
    assert result == prefix + "\n" + header + "| a |\n| z |\n"


def test_sort_preserves_lone_pipe_boundary():
    header = "| Value |\n| --- |\n"
    suffix = "|\n| follows the table |\n"
    result = row_order.sort_tables(header + "| z |\n| a |\n" + suffix, "report.md", [row_order.SortKey("Value", "text", False)])
    assert result == header + "| a |\n| z |\n" + suffix


def test_sort_keeps_borderless_backtick_row_in_the_table():
    header = "Value | Note\n--- | ---\n"
    later = "\x60\x60\x60z\x60\x60\x60 | first\n"
    earlier = "a | second\n"
    result = row_order.sort_tables(header + later + earlier, "report.md", [row_order.SortKey("Value", "text", False)])
    assert result == header + earlier + later


def test_sort_moves_dash_only_rows_and_remains_idempotent():
    header = "| Value | Note |\n| --- | --- |\n"
    dashes = "| - | - |\n"
    other_rows = "| z | first |\n| a | second |\n"
    keys = [row_order.SortKey("Value", "exact", True)]
    result = row_order.sort_tables(header + dashes + other_rows, "report.md", keys)
    assert result == header + other_rows + dashes
    assert row_order.sort_tables(result, "report.md", keys) == result


@pytest.mark.parametrize(("spec", "cell"), [("number", "NaN"), ("number", "1_000"), ("number", "1e99999999999999999999"), ("date", "2023-02-29"), ("date", "2024-1-01")])
def test_invalid_typed_cells_fail_even_in_single_row_tables(tmp_path, capsys, spec, cell):
    file = tmp_path / "report.md"
    source = "| Value |\n| --- |\n| {} |\n".format(cell)
    file.write_text(source)
    assert cli.main(["--sort-by", "Value=" + spec, "--write", str(file)]) == 2
    assert ":3:" in capsys.readouterr().err
    assert file.read_text() == source


@pytest.mark.parametrize(
    "source",
    [
        "| Value | Value |\n| --- | --- |\n| z | a |\n",
        "| Value | Other |\n| --- |\n| z | a |\n",
        "| Value | Other |\n| --- | --- |\n| z |\n",
        "| Other |\n| --- |\n| Value |\n| --- |\n| z |\n",
        "> quote\nparagraph continuation\n| Value |\n| --- |\n| z |\n",
        "> - item\n| Value |\n| --- |\n| z |\n| a |\n",
    ],
)
def test_sort_refuses_missing_ambiguous_or_malformed_tables(tmp_path, source):
    file = tmp_path / "report.md"
    file.write_text(source)
    assert cli.main(["--sort-by", "Value", "--write", str(file)]) == 2
    assert file.read_text() == source


@pytest.mark.parametrize("specs", [("=text",), ("X=",), ("X=number:sideways",), ("X=natural:",), ("X=unknown",), ("X", "X=number")])
def test_sort_rejects_bad_key_options(specs):
    arguments = [argument for spec in specs for argument in ("--sort-by", spec)]
    with pytest.raises(SystemExit) as exc:
        cli.main([*arguments, "--check", "report.md"])
    assert exc.value.code == 2
