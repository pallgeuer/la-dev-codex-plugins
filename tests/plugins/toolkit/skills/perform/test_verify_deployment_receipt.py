"""CLI and file safety checks for the workspace deployment verifier."""

import errno
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[5]
VERIFIER = PROJECT_ROOT / "plugins/toolkit/skills/perform/references/repository_setup" / "docs/guides/computer_workspace/templates/automation/scripts/verify-deployment/verify-deployment.py"


@pytest.fixture
def receipt_and_target(tmp_path):
    """Create an accepted receipt and a regular copy owned by the test user."""
    target = tmp_path / "deployed copy"
    content = b"private fixture content"
    target.write_bytes(content)
    target.chmod(0o600)
    row = {"path": str(target), "mode": 0o600, "sha256": hashlib.sha256(content).hexdigest()}
    receipt = tmp_path / "private receipt.json"
    receipt.write_text(json.dumps({"version": 1, "files": [row]}), encoding="utf-8")
    return receipt, target


def invoke(receipt, cwd):
    """Run the verifier without relying on the deployed file's directory."""
    return run_helper(["--receipt", str(receipt)], cwd)


def run_helper(arguments, cwd):
    """Invoke the bundled helper with a bounded wait."""
    command = [sys.executable, "-B", str(VERIFIER), *arguments]
    return subprocess.run(command, check=False, cwd=cwd, capture_output=True, text=True, timeout=5)


def test_matching_receipt_from_another_directory(receipt_and_target, tmp_path):
    receipt, target = receipt_and_target
    elsewhere = tmp_path / "working directory"
    elsewhere.mkdir()
    original_receipt = receipt.read_bytes()
    original_target = target.read_bytes()

    result = invoke(receipt, elsewhere)

    assert result.returncode == 0
    assert json.loads(result.stdout) == {"matches": True, "changed": []}
    assert not result.stderr
    assert receipt.read_bytes() == original_receipt
    assert target.read_bytes() == original_target


def test_candidate_round_trip_preserves_path_spelling_and_order(receipt_and_target):
    receipt, target = receipt_and_target
    accepted = receipt.read_bytes()
    second = target.with_name("another copy")
    second.write_bytes(b"second file")
    second.chmod(0o644)
    spelled_target = str(target.parent) + "/./" + target.name

    result = run_helper(["--candidate", spelled_target, str(second)], target.parent)

    assert result.returncode == 0
    assert not result.stderr
    assert json.loads(result.stdout) == {
        "version": 1,
        "files": [
            {"path": spelled_target, "mode": 0o600, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()},
            {"path": str(second), "mode": 0o644, "sha256": hashlib.sha256(second.read_bytes()).hexdigest()},
        ],
    }
    assert receipt.read_bytes() == accepted
    candidate = receipt.with_name("candidate.json")
    candidate.write_text(result.stdout, encoding="utf-8")
    comparison = invoke(candidate, target.parent)
    assert comparison.returncode == 0
    assert json.loads(comparison.stdout) == {"matches": True, "changed": []}


@pytest.mark.parametrize("bad_path", ["relative", "duplicate", "missing", "symlink", "directory", "fifo", "trailing_slash"])
def test_candidate_rejects_bad_target_without_partial_output(receipt_and_target, bad_path):
    receipt, target = receipt_and_target
    accepted = receipt.read_bytes()
    other = target.with_name("other copy")
    operand = str(other)
    if bad_path == "relative":
        operand = target.name
    elif bad_path == "duplicate":
        operand = str(target)
    elif bad_path == "symlink":
        other.symlink_to(target)
    elif bad_path == "directory":
        other.mkdir()
    elif bad_path == "fifo":
        os.mkfifo(other)
    elif bad_path == "trailing_slash":
        operand = str(target) + "/"

    result = run_helper(["--candidate", str(target), operand], target.parent)

    assert result.returncode == 2
    assert not result.stdout
    assert result.stderr
    assert receipt.read_bytes() == accepted


@pytest.mark.parametrize("mode", ["--candidate", "--receipt"])
def test_mode_option_must_occur_once(receipt_and_target, mode):
    receipt, target = receipt_and_target
    missing = target.with_name("missing first operand")
    valid = target if mode == "--candidate" else receipt

    result = run_helper([mode, str(missing), mode, str(valid)], target.parent)

    assert result.returncode == 2
    assert not result.stdout
    assert result.stderr


def test_candidate_keeps_distinct_hardlink_paths(receipt_and_target):
    receipt, target = receipt_and_target
    second_path = target.with_name("second deployed path")
    os.link(target, second_path)

    result = run_helper(["--candidate", str(target), str(second_path)], target.parent)
    assert result.returncode == 0
    assert [entry["path"] for entry in json.loads(result.stdout)["files"]] == [str(target), str(second_path)]

    receipt.write_text(result.stdout, encoding="utf-8")
    second_path.unlink()
    comparison = invoke(receipt, target.parent)
    assert comparison.returncode == 1
    assert json.loads(comparison.stdout) == {"matches": False, "changed": [str(second_path)]}


def test_candidate_and_verification_modes_are_exclusive(receipt_and_target):
    receipt, target = receipt_and_target

    result = run_helper(["--receipt", str(receipt), "--candidate", str(target)], target.parent)

    assert result.returncode == 2
    assert not result.stdout


@pytest.mark.parametrize("suffix", ["/", "/."])
def test_receipt_path_keeps_trailing_components(receipt_and_target, suffix):
    receipt, target = receipt_and_target

    result = invoke(str(receipt) + suffix, target.parent)

    assert result.returncode == 2
    assert not result.stdout
    assert result.stderr


@pytest.mark.parametrize("suffix", ["/", "/."])
def test_malformed_recorded_target_is_reported_as_missing(receipt_and_target, suffix):
    receipt, target = receipt_and_target
    data = json.loads(receipt.read_text(encoding="utf-8"))
    data["files"][0]["path"] += suffix
    receipt.write_text(json.dumps(data), encoding="utf-8")

    result = invoke(receipt, target.parent)

    assert result.returncode == 1
    assert json.loads(result.stdout) == {"matches": False, "changed": [str(target) + suffix]}


@pytest.mark.parametrize("difference", ["content", "mode", "missing", "symlink", "directory", "fifo"])
def test_reports_drift_without_disclosing_contents(receipt_and_target, difference):
    receipt, target = receipt_and_target
    if difference == "content":
        target.write_text("changed fixture content", encoding="utf-8")
    elif difference == "mode":
        target.chmod(0o644)
    else:
        target.unlink()
        if difference == "symlink":
            original = target.with_name("regular copy")
            original.write_bytes(b"private fixture content")
            original.chmod(0o600)
            target.symlink_to(original)
        elif difference == "directory":
            target.mkdir()
        elif difference == "fifo":
            os.mkfifo(target)

    result = invoke(receipt, target.parent)

    assert result.returncode == 1
    assert json.loads(result.stdout) == {"matches": False, "changed": [str(target)]}
    assert not result.stderr


@pytest.mark.parametrize("kind", ["fifo", "directory", "symlink"])
def test_nonregular_receipt_is_rejected_without_blocking(receipt_and_target, kind):
    receipt, target = receipt_and_target
    saved = receipt.with_name("saved receipt")
    receipt.rename(saved)
    if kind == "fifo":
        os.mkfifo(receipt)
    elif kind == "directory":
        receipt.mkdir()
    else:
        receipt.symlink_to(saved)

    result = invoke(receipt, target.parent)

    assert result.returncode == 2
    assert not result.stdout
    assert result.stderr


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_rejects_non_json_constants_in_extra_fields(receipt_and_target, constant):
    receipt, target = receipt_and_target
    data = receipt.read_text(encoding="utf-8")
    receipt.write_text(data[:-1] + ', "extra": ' + constant + "}", encoding="utf-8")

    assert invoke(receipt, target.parent).returncode == 2


def test_accepts_valid_extra_fields(receipt_and_target):
    receipt, target = receipt_and_target
    data = json.loads(receipt.read_text(encoding="utf-8"))
    data["owner_metadata"] = {"verified": True}
    data["files"][0]["role"] = "launcher"
    receipt.write_text(json.dumps(data), encoding="utf-8")

    assert invoke(receipt, target.parent).returncode == 0


@pytest.mark.parametrize(
    "change",
    [
        {"version": 2},
        {"version": True},
        {"files": []},
        {"files": "not a list"},
        {"files": ["not an entry"]},
    ],
)
def test_invalid_receipt_structure(receipt_and_target, change):
    receipt, target = receipt_and_target
    data = json.loads(receipt.read_text(encoding="utf-8"))
    data.update(change)
    receipt.write_text(json.dumps(data), encoding="utf-8")

    result = invoke(receipt, target.parent)

    assert result.returncode == 2
    assert not result.stdout
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("path", "relative"),
        ("path", "/bad\0path"),
        ("path", "/bad\ud800"),
        ("mode", True),
        ("mode", 0o10000),
        ("sha256", "invalid"),
    ],
)
def test_invalid_file_entry(receipt_and_target, field, value):
    receipt, target = receipt_and_target
    data = json.loads(receipt.read_text(encoding="utf-8"))
    data["files"][0][field] = value
    receipt.write_text(json.dumps(data), encoding="utf-8")

    assert invoke(receipt, target.parent).returncode == 2


@pytest.mark.parametrize("invalid", ["duplicate", "malformed", "missing", "repeated_path"])
def test_invalid_receipt_input_is_controlled(receipt_and_target, invalid):
    receipt, target = receipt_and_target
    if invalid == "missing":
        receipt.unlink()
    elif invalid == "duplicate":
        receipt.write_text('{"version": 1, ' + receipt.read_text(encoding="utf-8")[1:], encoding="utf-8")
    elif invalid == "malformed":
        receipt.write_text("{", encoding="utf-8")
    else:
        data = json.loads(receipt.read_text(encoding="utf-8"))
        data["files"].extend(data["files"][:])
        receipt.write_text(json.dumps(data), encoding="utf-8")

    result = invoke(receipt, target.parent)

    assert result.returncode == 2
    assert not result.stdout
    assert "Traceback" not in result.stderr


@pytest.fixture
def verifier():
    """Import the exact bundled payload for deterministic race checks."""
    spec = importlib.util.spec_from_file_location("receipt_verifier", VERIFIER)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_candidate_builder_consumes_iterator_once(verifier, receipt_and_target):
    _, target = receipt_and_target
    result = verifier.candidate_receipt(iter([str(target)]))
    assert [entry["path"] for entry in result["files"]] == [str(target)]

    with pytest.raises(ValueError, match="at least one path"):
        verifier.candidate_receipt(iter(()))


def test_candidate_rejects_non_utf8_path_before_file_access(verifier, receipt_and_target, monkeypatch):
    _, target = receipt_and_target

    def unexpected_check(_path):
        pytest.fail("candidate inspected a target before validating every path")

    monkeypatch.setattr(verifier.os, "lstat", unexpected_check)
    with pytest.raises(UnicodeEncodeError):
        verifier.candidate_receipt([str(target), str(target) + "\udcff"])


def test_invalid_later_entry_is_rejected_before_target_access(verifier, receipt_and_target, monkeypatch):
    receipt, _ = receipt_and_target
    data = json.loads(receipt.read_text(encoding="utf-8"))
    data["files"].append(dict(data["files"][0], path="/bad\ud800"))
    receipt.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [str(VERIFIER), "--receipt", str(receipt)])

    def unexpected_check(_row):
        pytest.fail("The verifier accessed a target before validating every entry")

    monkeypatch.setattr(verifier, "matches_file", unexpected_check)
    with pytest.raises(SystemExit) as error:
        verifier.main()
    assert error.value.code == 2


def test_other_owner_is_drift(verifier, receipt_and_target, monkeypatch):
    receipt, _ = receipt_and_target
    another_uid = os.getuid() + 1
    monkeypatch.setattr(verifier.os, "getuid", lambda: another_uid)

    assert not verifier.matches_file(json.loads(receipt.read_text(encoding="utf-8"))["files"][0])


def test_replacement_symlink_during_open_is_refused(verifier, receipt_and_target, monkeypatch):
    receipt, target = receipt_and_target
    row = json.loads(receipt.read_text(encoding="utf-8"))["files"][0]
    replacement = target.with_name("replacement")
    replacement.write_bytes(target.read_bytes())
    replacement.chmod(0o600)
    real_open = os.open

    def replace_before_open(path, flags):
        target.unlink()
        target.symlink_to(replacement)
        return real_open(path, flags)

    monkeypatch.setattr(verifier.os, "open", replace_before_open)
    try:
        verifier.matches_file(row)
    except OSError as error:
        actual_errno = error.errno
    else:
        pytest.fail("The verifier opened a replacement symlink")
    assert actual_errno == errno.ELOOP


def test_directory_replacement_closes_file_descriptor(verifier, receipt_and_target, monkeypatch):
    receipt, target = receipt_and_target
    row = json.loads(receipt.read_text(encoding="utf-8"))["files"][0]
    real_open = os.open
    real_close = os.close
    descriptors = []
    closed = []

    def replace_before_open(path, flags):
        target.unlink()
        target.mkdir()
        descriptor = real_open(path, flags)
        descriptors.append(descriptor)
        return descriptor

    def close_and_record(descriptor):
        real_close(descriptor)
        closed.append(descriptor)

    monkeypatch.setattr(verifier.os, "open", replace_before_open)
    monkeypatch.setattr(verifier.os, "close", close_and_record)
    try:
        verifier.matches_file(row)
    except OSError:
        assert len(descriptors) == 1
        assert closed == descriptors
    else:
        pytest.fail("the helper accepted a replacement directory")


def test_rejects_nonregular_receipt_before_open(verifier, receipt_and_target, monkeypatch, capsys):
    receipt, _ = receipt_and_target
    receipt.unlink()
    os.mkfifo(receipt)

    def unexpected_open(*_args):
        pytest.fail("the helper opened a known FIFO receipt")

    monkeypatch.setattr(verifier.os, "open", unexpected_open)
    with pytest.raises(SystemExit) as error:
        verifier.main(["--receipt", str(receipt)])
    assert error.value.code == 2
    assert not capsys.readouterr().out


def test_replacement_receipt_after_target_check_is_incomplete(verifier, receipt_and_target, monkeypatch, capsys):
    receipt, target = receipt_and_target
    replacement = receipt.with_name("replacement.json")
    replacement.write_bytes(receipt.read_bytes())
    original_match = verifier.matches_file

    def match_then_replace(row):
        matches = original_match(row)
        assert matches
        replacement.replace(receipt)
        return matches

    monkeypatch.setattr(verifier, "matches_file", match_then_replace)
    with pytest.raises(SystemExit) as error:
        verifier.main(["--receipt", str(receipt)])
    assert error.value.code == 2
    assert not capsys.readouterr().out
    assert invoke(receipt, target.parent).returncode == 0


def test_digest_does_not_follow_an_appending_file(verifier, receipt_and_target, monkeypatch):
    _, target = receipt_and_target
    target.write_bytes(b"x" * 65536)
    processed = []

    class AppendingHash:
        def update(self, content):
            processed.append(len(content))
            if len(processed) <= 2:
                with target.open("ab") as stream:
                    stream.write(b"x" * 65536)

        def hexdigest(self):
            return "0" * 64

    monkeypatch.setattr(verifier.hashlib, "sha256", AppendingHash)
    try:
        verifier.candidate_receipt([str(target)])
    except OSError:
        assert processed == [65536]
    else:
        pytest.fail("the helper accepted a growing file")


@pytest.mark.parametrize("mode", ["--receipt", "--candidate"])
def test_mutation_during_hash_is_incomplete(verifier, receipt_and_target, monkeypatch, capsys, mode):
    receipt, target = receipt_and_target
    operand = receipt if mode == "--receipt" else target
    real_sha256 = hashlib.sha256

    class ChangingHash:
        def update(self, _content):
            target.write_bytes(b"edited mid-check")

        def hexdigest(self):
            return real_sha256(b"private fixture content").hexdigest()

    monkeypatch.setattr(verifier.hashlib, "sha256", ChangingHash)
    with pytest.raises(SystemExit) as error:
        verifier.main([mode, str(operand)])
    assert error.value.code == 2
    assert not capsys.readouterr().out
