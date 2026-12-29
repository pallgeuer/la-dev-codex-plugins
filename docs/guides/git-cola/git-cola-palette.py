#!/usr/bin/python3 -B
"""Launch the packaged Git Cola with the selected diff palette."""

import importlib
import json
import os
import re
import runpy
import sys
import warnings
from pathlib import Path

PACKAGED_ENTRY_POINT = Path("/usr/bin/git-cola")

SPAN_COLORS = {
    "added_inserted_format": "inserted_word",
    "removed_deleted_format": "deleted_word",
    "added_unchanged_format": "preserved_new_word",
    "removed_unchanged_format": "preserved_old_word",
    "added_replaced_format": "replaced_new_word",
    "removed_replaced_format": "replaced_old_word",
}


def unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f"duplicate field {key!r}")
        fields[key] = value
    return fields


def load_palette(path):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(data, dict) or data.keys() != {"version", "colors"} or type(data["version"]) is not int or data["version"] != 1:
        raise ValueError("unsupported palette schema")
    colors = data["colors"]
    expected = set(SPAN_COLORS.values()) | {"added_line", "deleted_line", "whole_line_text", "trailing_whitespace"}
    if not isinstance(colors, dict) or colors.keys() != expected:
        raise ValueError("palette fields do not match schema")
    for name, value in colors.items():
        if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            raise ValueError(f"{name} must be a #RRGGBB color")
    return colors


def install_palette(colors):
    # Import the packaged dependencies inside the stock-color fallback boundary.
    highlighter = importlib.import_module("cola.widgets.diff").DiffSyntaxHighlighter
    qt_gui = importlib.import_module("qtpy.QtGui")

    configure = highlighter._configure_colors
    line_formats = highlighter.get_formats_for_diff_text
    if not callable(configure) or not callable(line_formats):
        raise TypeError("Git Cola's diff highlighter has changed")
    palette = {key: qt_gui.QColor(value) for key, value in colors.items()}

    def recolor(original, background, foreground=None):
        result = qt_gui.QTextCharFormat(original)
        result.setBackground(palette[background])
        if foreground is not None:
            result.setForeground(palette[foreground])
        return result

    def configure_colors(self, *args, **kwargs):
        configure(self, *args, **kwargs)
        try:
            styles = self.intraline_styles
            spans = {name: recolor(getattr(styles, name), color) for name, color in SPAN_COLORS.items()}
            added = recolor(self.diff_add_fmt, "added_line", "whole_line_text")
            deleted = recolor(self.diff_remove_fmt, "deleted_line", "whole_line_text")
            whitespace = recolor(self.bad_whitespace_fmt, "trailing_whitespace")
        except (AttributeError, TypeError) as error:
            warnings.warn(f"Git Cola is using stock diff colors: {error}", stacklevel=2)
            return
        for name, style in spans.items():
            setattr(styles, name, style)
        self.diff_add_fmt = added
        self.diff_remove_fmt = deleted
        self.bad_whitespace_fmt = whitespace

    def prioritize_whitespace(self, *args, **kwargs):
        result = line_formats(self, *args, **kwargs)
        whitespace = getattr(self, "bad_whitespace_fmt", None)
        if whitespace is not None and isinstance(result, tuple) and len(result) == 2 and isinstance(result[1], list) and all(isinstance(entry, tuple) and len(entry) == 3 for entry in result[1]):
            # An inline span can include the trailing spaces on a '+' line.
            formatting = result[1]
            formatting.sort(key=lambda entry: entry[2] is whitespace)
        return result

    highlighter._configure_colors = configure_colors
    highlighter.get_formats_for_diff_text = prioritize_whitespace


def main():
    if not PACKAGED_ENTRY_POINT.is_absolute() or PACKAGED_ENTRY_POINT.resolve() == Path(__file__).resolve():
        raise SystemExit("Set PACKAGED_ENTRY_POINT to the absolute path of the packaged Python launcher.")
    config_home = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    try:
        install_palette(load_palette(config_home / "git-cola" / "diff-colors.json"))
    except (OSError, ValueError, ImportError, AttributeError, TypeError) as error:
        print(f"Git Cola is using stock diff colors: {error}", file=sys.stderr)
    runpy.run_path(str(PACKAGED_ENTRY_POINT), run_name="__main__")


if __name__ == "__main__":
    main()
