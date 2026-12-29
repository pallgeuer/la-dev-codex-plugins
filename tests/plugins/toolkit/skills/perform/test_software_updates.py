"""Portable software maintenance status and setup contracts."""

import datetime
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[5]
WORKSPACE = ROOT / "docs/guides/computer_workspace/templates"
CHECKER = WORKSPACE / "automation" / "scripts" / "software-updates" / "status.py"
SPEC = importlib.util.spec_from_file_location("workspace_software_updates", CHECKER)
assert SPEC is not None
assert SPEC.loader is not None
STATUS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STATUS)


@pytest.fixture
def workspace(tmp_path):
    """Populate an isolated workspace with the shipped empty records."""
    for relative_path in (STATUS.CONFIG, STATUS.INVENTORY):
        (tmp_path / relative_path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(str(WORKSPACE / relative_path), str(tmp_path / relative_path))
    return tmp_path


def save(workspace, items, aptup_item=None):
    """Configure the fixture with synthetic inventory and a monthly cadence."""
    (workspace / STATUS.CONFIG).write_text(json.dumps({"version": 1, "cadences": {"monthly": {"months": 1}}, "aptup_item": aptup_item}), encoding="utf-8")
    (workspace / STATUS.INVENTORY).write_text(json.dumps({"version": 1, "items": items}), encoding="utf-8")


def item(**overrides):
    """Create one synthetic application with no existing checkpoint."""
    result = {
        "host": "test-pc",
        "name": "Package",
        "method": "Test source",
        "source": "software/package.md",
        "cadence": "monthly",
        "last_review": None,
        "last_upgrade": None,
        "record": None,
        "follow_up": None,
    }
    result.update(overrides)
    return result


def test_empty_inventory_has_single_recurring_entry(workspace):
    """An unconfigured template starts no maintenance and reports setup status."""
    result = STATUS.report(workspace, datetime.date(2028, 2, 1))
    assert result["items"] == []
    assert result["task_list"]["category"] == "Recurring"
    assert result["aptup_stamp"]["status"] == "disabled"


@pytest.mark.parametrize(("review", "now", "due"), [("2027-01-31", "2027-02-28", "2027-02-28"), ("2028-01-31", "2028-02-29", "2028-02-29")])
def test_verified_noop_advances_to_clamped_month_end(workspace, review, now, due):
    """A verified no-op advances review without recording an installation."""
    save(workspace, {"one": item(last_review=review, record="history/review.md")})
    result = STATUS.report(workspace, STATUS.parse_date(now))
    assert result["items"][0]["due_on"] == due
    assert result["items"][0]["last_upgrade"] is None
    assert result["task_list"]["category"] == "Pending now"


def test_first_review_and_deferrals_share_one_catalog_entry(workspace):
    """Due work takes precedence over transition, deferral and recurring items."""
    save(
        workspace,
        {
            "first": item(),
            "deferred": item(follow_up={"state": "deferred", "detail": "Vendor review", "revisit_on": "2028-03-01"}),
            "transition": item(follow_up={"state": "transition", "detail": "Reboot", "revisit_on": None}),
            "recurring": item(last_review="2028-02-01", record="history/last.md"),
        },
    )
    result = STATUS.report(workspace, datetime.date(2028, 2, 2))
    assert result["task_list"]["category"] == "Pending now"
    assert [entry["category"] for entry in result["items"]] == ["Pending now", "Deferred", "After reboot, sleep/resume or fresh login", "Recurring"]
    result = STATUS.report(workspace, datetime.date(2028, 3, 1))
    assert result["items"][1]["category"] == "Pending now"


def test_stamp_is_local_and_preserves_outstanding_work(workspace, monkeypatch):
    """The native stamp changes only its own host and never clears an open issue."""
    monkeypatch.setattr(STATUS.socket, "gethostname", lambda: "test-pc.example")
    monkeypatch.setenv("HOME", str(workspace))
    today = datetime.date(2028, 3, 20)
    stamp = workspace / STATUS.STAMP
    stamp.parent.mkdir(parents=True)
    save(workspace, {"apt": item(last_review="2028-01-20", record="history/apt.md")}, "apt")
    assert STATUS.report(workspace, today)["aptup_stamp"]["status"] == "missing"
    stamp.touch()
    for day, expected in ((19, "valid"), (21, "future")):
        seconds = datetime.datetime(2028, 3, day, 12).timestamp()
        os.utime(str(stamp), (seconds, seconds))
        assert STATUS.report(workspace, today)["aptup_stamp"]["status"] == expected
    seconds = datetime.datetime(2028, 3, 19, 12).timestamp()
    os.utime(str(stamp), (seconds, seconds))
    result = STATUS.report(workspace, today)
    assert result["items"][0]["effective_review"] == "2028-03-19"
    assert result["items"][0]["due_on"] == "2028-04-19"
    assert result["items"][0]["last_upgrade"] is None
    save(workspace, {"apt": item(follow_up={"state": "pending", "detail": "Specific package unresolved", "revisit_on": None})}, "apt")
    assert STATUS.report(workspace, today)["task_list"]["category"] == "Pending now"
    monkeypatch.setattr(STATUS.socket, "gethostname", lambda: "other-pc")
    assert STATUS.report(workspace, today)["aptup_stamp"]["status"] == "other host"
    monkeypatch.setattr(STATUS.socket, "gethostname", lambda: "test-pc")
    stamp.unlink()
    stamp.symlink_to(workspace / STATUS.CONFIG)
    assert STATUS.report(workspace, today)["aptup_stamp"]["status"] == "invalid"


@pytest.mark.parametrize("value", ['{"version":1,"version":1,"items":{}}', '{"version":2,"items":{}}'])
def test_invalid_inventory_is_not_used(workspace, value):
    """Duplicate fields or changed schema cannot silently change status."""
    (workspace / STATUS.INVENTORY).write_text(value, encoding="utf-8")
    with pytest.raises(ValueError, match=r"duplicate JSON key|unsupported schema version"):
        STATUS.report(workspace, datetime.date(2028, 1, 1))


def test_workspace_action_is_plan_only_and_high_effort(load_catalog, tmp_path):
    """The generated workspace catalog exposes the portable planning action."""
    source = (WORKSPACE / "maintenance.md").read_text(encoding="utf-8")
    payload = re.search(r"```json\n(.*?)\n```", source, re.S)
    assert payload is not None
    (tmp_path / "actions.json").write_text(payload.group(1), encoding="utf-8")
    catalog = load_catalog(tmp_path)
    action = catalog.inspect("software-updates[agnostic]")
    assert action.to_dict()["mode"] == "plan"
    assert action.action.fields["reasoning_effort"] == action.action.fields["plan_reasoning_effort"] == "high"
    assert action.action.fields["requires_interactive"]
    assert action.action.fields["no_edits"]


def test_optional_aptup_tail_marks_only_success(tmp_path):
    """The documented shell addition preserves an existing marker on failure."""
    guide = CHECKER.with_name("README.md").read_text(encoding="utf-8")
    tail = next(line for line in guide.splitlines() if line.startswith("&& "))
    script = (
        'sudo() { [[ "$*" != "$FAILED" ]]; }\nshopt -s expand_aliases\nalias aptup=\'sudo apt update && sudo apt upgrade && sudo apt full-upgrade && sudo apt --purge autoremove ' + tail + "'\naptup\n"
    )
    stamp = tmp_path / STATUS.STAMP
    for failure in ("apt update", "apt upgrade", "apt full-upgrade", "apt --purge autoremove", "", "apt upgrade", ""):
        previous = stamp.stat().st_mtime_ns if stamp.exists() else None
        result = subprocess.run(["bash", "--noprofile", "--norc", "-c", script], env=dict(os.environ, HOME=str(tmp_path), FAILED=failure), check=False)
        if failure:
            assert result.returncode != 0
            assert (stamp.stat().st_mtime_ns if stamp.exists() else None) == previous
        else:
            assert result.returncode == 0
            assert stamp.is_file()
            assert stamp.stat().st_size == 0
            if previous is not None:
                assert stamp.stat().st_mtime_ns > previous
            os.utime(str(stamp), (1, 1))


def test_cli_reports_missing_subject_inventory(workspace, capsys, monkeypatch):
    """Missing canonical inventory is an explicit unknown result."""
    (workspace / STATUS.INVENTORY).unlink()
    monkeypatch.setattr(sys, "argv", ["status.py", "--repo", str(workspace), "--as-of", "2028-02-01", "--json"])
    assert STATUS.main() == 2
    assert str(STATUS.INVENTORY) in capsys.readouterr().err
