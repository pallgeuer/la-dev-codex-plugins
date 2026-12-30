"""ASCII-only repository source and configuration checks."""

import os
import pathlib
import subprocess
import sys

import pytest

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[2]


def ascii_path(path):
    """Return one filesystem path with non-ASCII code points escaped."""
    return str(path).encode("ascii", errors="backslashreplace").decode("ascii")


def unexpected_characters(path, line):
    """Return disallowed characters on one line, allowing middle dots in Markdown."""
    if line.isascii():
        return []
    if path.suffix.lower() in {".md", ".markdown"}:
        line = line.replace("\N{MIDDLE DOT}", "")
    return sorted({character for character in line if not character.isascii()})


def repository_files():
    """Return existing tracked and nonignored untracked repository files."""
    completed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=str(REPOSITORY_ROOT),
        stdout=subprocess.PIPE,
        check=True,
    )
    paths = []
    for raw_path in completed.stdout.split(b"\0"):
        if not raw_path:
            continue
        relative_path = pathlib.PurePosixPath(os.fsdecode(raw_path))
        path = REPOSITORY_ROOT.joinpath(*relative_path.parts)
        if not path.is_symlink() and path.is_file():
            paths.append(relative_path)
    return paths


def test_repository_files_preserves_non_utf8_paths(monkeypatch, tmp_path):
    raw_path = b"bad-\xff.py"
    relative_path = pathlib.PurePosixPath(os.fsdecode(raw_path))
    tmp_path.joinpath(*relative_path.parts).write_text("ASCII\n", encoding="ascii")
    monkeypatch.setattr(sys.modules[__name__], "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(subprocess, "run", lambda *_args, **_kwargs: subprocess.CompletedProcess([], 0, stdout=raw_path + b"\0"))
    assert repository_files() == [relative_path]
    assert ascii_path(relative_path) == "bad-\\udcff.py"


def test_repository_files_excludes_symlinks(monkeypatch, tmp_path):
    external = tmp_path.parent / "external-non-ascii.py"
    external.write_text("\u03bb\n", encoding="utf-8")
    (tmp_path / "external.py").symlink_to(external)
    (tmp_path / "broken.py").symlink_to("missing.py")
    (tmp_path / "regular.py").write_text("ASCII\n", encoding="ascii")
    monkeypatch.setattr(sys.modules[__name__], "REPOSITORY_ROOT", tmp_path)
    monkeypatch.setattr(subprocess, "run", lambda *_args, **_kwargs: subprocess.CompletedProcess([], 0, stdout=b"external.py\0broken.py\0regular.py\0"))
    assert repository_files() == [pathlib.PurePosixPath("regular.py")]


@pytest.mark.parametrize("filename", ["guide.md", "notes.MARKDOWN"])
def test_markdown_allows_middle_dots_but_rejects_bullets(filename):
    assert unexpected_characters(pathlib.PurePosixPath(filename), "A \N{MIDDLE DOT} B \N{BULLET} C") == ["\N{BULLET}"]


@pytest.mark.parametrize("filename", ["script.py", "actions.json"])
def test_source_and_configuration_reject_middle_dots(filename):
    assert unexpected_characters(pathlib.PurePosixPath(filename), "A \N{MIDDLE DOT} B") == ["\N{MIDDLE DOT}"]


def test_repository_text_files_use_only_allowed_non_ascii_characters():
    unexpected = []
    for relative_path in repository_files():
        path = REPOSITORY_ROOT.joinpath(*relative_path.parts)
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for line_number, line in enumerate(text.splitlines(), 1):
            characters = unexpected_characters(relative_path, line)
            if characters:
                escaped = ", ".join("U+{:04X}".format(ord(character)) for character in characters)
                unexpected.append("{}:{} ({})".format(ascii_path(relative_path), line_number, escaped))
    assert not unexpected, "Unexpected non-ASCII characters:\n{}".format("\n".join(unexpected))
