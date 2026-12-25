#!/usr/bin/env python3
"""Dependency-free smoke checks for an installed Python distribution."""

import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import sqlite3
import subprocess
import sys
import tempfile

import la_dev_codex_plugins
import la_dev_codex_plugins.argparse_completion as argparse_completion
import la_dev_codex_plugins.directory_checksums as directory_checksums
import la_dev_codex_plugins.markdown_tables as markdown_tables
import la_dev_codex_plugins.pytest_isolation as pytest_isolation
import la_dev_codex_plugins.release_checksums as release_checksums


def run(command, environment=None, cwd=None):
    """Run one command and require successful UTF-8 output."""
    completed = subprocess.run(
        command,
        cwd=cwd,
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=20,
        check=False,
    )
    stdout = completed.stdout.decode("utf-8", errors="replace")
    stderr = completed.stderr.decode("utf-8", errors="replace")
    if completed.returncode != 0:
        raise AssertionError("Command failed with exit code {}: {!r}\nstdout:\n{}\nstderr:\n{}".format(completed.returncode, command, stdout, stderr))
    return stdout, stderr


def smoke_isolated_command(executable, expected_version):
    """Prove that the installed command ignores hostile import roots."""
    with tempfile.TemporaryDirectory(prefix="la-dev-codex-plugins-package-smoke-") as temporary_directory:
        temporary_root = pathlib.Path(temporary_directory)
        hostile_package = temporary_root / "la_dev_codex_plugins"
        hostile_package.mkdir()
        (hostile_package / "__init__.py").write_text('raise RuntimeError("hostile package loaded")\n', encoding="ascii")
        environment = dict(os.environ)
        environment["PYTHONPATH"] = str(temporary_root)
        environment["CODEX_PERFORM_PYTHON"] = str(temporary_root / "hostile-python")

        stdout, stderr = run([executable, "--version"], environment=environment, cwd=str(temporary_root))
        if stdout.strip() != "codex-perform {}".format(expected_version) or stderr:
            raise AssertionError("Unexpected version output: stdout={!r}, stderr={!r}".format(stdout, stderr))

        stdout, stderr = run([executable, "--help"], environment=environment, cwd=str(temporary_root))
        if not stdout.startswith("usage: codex-perform ") or stderr:
            raise AssertionError("Unexpected help output: stdout={!r}, stderr={!r}".format(stdout, stderr))


def smoke_plugin_root(executable, plugin_root):
    """Exercise the installed command against one external Toolkit plugin."""
    stdout, stderr = run([executable, "--plugin-root", plugin_root, "show", "ensure-ascii-only", "--json"])
    payload = json.loads(stdout)
    if payload.get("selector") != "ensure-ascii-only[agnostic]" or stderr:
        raise AssertionError("Unexpected Toolkit result: payload={!r}, stderr={!r}".format(payload, stderr))


def smoke_reusable_tools(expected_version):
    """Exercise dependency-free library APIs and their installed commands."""
    if importlib.util.find_spec("pytest") is not None:
        raise AssertionError("The base no-dependency environment unexpectedly contains pytest")

    source = "| A | B |\n|---|---|\n|x|y|\n"
    expected = "| A | B |\n|---|---|\n| x | y |\n"
    if markdown_tables.normalize_markdown_tables(source) != expected:
        raise AssertionError("Markdown table library returned unexpected canonical text")
    if "pytest" in sys.modules:
        raise AssertionError("Importing the pytest-isolation package imported pytest")
    if pytest_isolation.PLUGIN_MODULE != "la_dev_codex_plugins.pytest_isolation.plugin":
        raise AssertionError("The pytest-isolation package exposes an unexpected plugin module")

    parser = argparse.ArgumentParser()
    parser.add_argument("--format", choices=("json", "text"))
    generated = argparse_completion.render_bash(parser, command="render-fixture")
    if "--format" not in generated or not generated.endswith("render-fixture\n"):
        raise AssertionError("Installed argparse completion renderer returned unexpected script")

    with tempfile.TemporaryDirectory(prefix="la-dev-reusable-tools-smoke-") as temporary_directory:
        markdown_path = pathlib.Path(temporary_directory) / "table.md"
        markdown_path.write_text(source, encoding="utf-8")
        if markdown_tables.select_markdown_paths(markdown_path, use_config=False) != (markdown_path,):
            raise AssertionError("Markdown path selector returned unexpected paths")
        artifact = pathlib.Path(temporary_directory) / "artifact.bin"
        artifact.write_bytes(b"release artifact\n")
        expected_manifest = "{}  artifact.bin\n".format(hashlib.sha256(b"release artifact\n").hexdigest())
        if release_checksums.generate_sha256_manifest(artifact) != expected_manifest:
            raise AssertionError("Release checksum library returned unexpected manifest text")

        tree = pathlib.Path(temporary_directory) / "tree"
        tree.mkdir()
        (tree / "one").write_bytes(b"fixture")
        (tree / "link").symlink_to("missing")
        baseline = pathlib.Path(temporary_directory) / "tree.jsonl.gz"
        saved = pathlib.Path(temporary_directory) / "saved.jsonl.gz"
        summary = directory_checksums.create_manifest(tree, baseline, jobs=2)
        if (summary.files, summary.symlinks) != (1, 1):
            raise AssertionError("Directory checksum library returned unexpected entry counts")
        checksums = shutil.which("la-dev-directory-checksums")
        if checksums is None:
            raise AssertionError("la-dev-directory-checksums is missing from PATH")
        run([checksums, "verify", str(tree), str(baseline)])
        run([checksums, "create", str(tree), str(saved)])
        run([checksums, "compare", str(baseline), str(saved)])

        source_db = pathlib.Path(temporary_directory) / "source.sqlite"
        snapshot_db = pathlib.Path(temporary_directory) / "snapshot.sqlite"
        with contextlib.closing(sqlite3.connect(str(source_db))) as db:
            db.execute("CREATE TABLE entry(value)")
            db.execute("INSERT INTO entry VALUES (42)")
            db.commit()
        snapshot_command = shutil.which("la-dev-sqlite-snapshot")
        if snapshot_command is None:
            raise AssertionError("la-dev-sqlite-snapshot is missing from PATH")
        run([snapshot_command, str(source_db), str(snapshot_db)])
        with contextlib.closing(sqlite3.connect(snapshot_db.as_uri() + "?mode=ro", uri=True)) as db:
            if db.execute("SELECT value FROM entry").fetchall() != [(42,)]:
                raise AssertionError("Unexpected content in the installed command's snapshot")

    for name in ("la-dev-directory-checksums", "la-dev-markdown-tables", "la-dev-release-checksums", "la-dev-sqlite-snapshot"):
        executable = shutil.which(name)
        if executable is None:
            raise AssertionError("{} is not available on PATH".format(name))
        stdout, stderr = run([executable, "--version"])
        if stdout.strip() != "{} {}".format(name, expected_version) or stderr:
            raise AssertionError("Unexpected {} version output: stdout={!r}, stderr={!r}".format(name, stdout, stderr))


def main(argv=None):
    """Run every installed-distribution smoke check."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-version", required=True)
    parser.add_argument("--plugin-root")
    args = parser.parse_args(argv)

    if sys.version_info < (3, 6):
        raise AssertionError("Python 3.6+ is required")
    if la_dev_codex_plugins.__version__ != args.expected_version:
        raise AssertionError("Imported version {!r} does not match {!r}".format(la_dev_codex_plugins.__version__, args.expected_version))
    executable = shutil.which("codex-perform")
    if executable is None:
        raise AssertionError("codex-perform is not available on PATH")

    smoke_isolated_command(executable, args.expected_version)
    smoke_reusable_tools(args.expected_version)
    if args.plugin_root is not None:
        smoke_plugin_root(executable, str(pathlib.Path(args.plugin_root).resolve()))
    print("Installed package smoke checks passed on Python {}.{}.{}.".format(*sys.version_info[:3]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
