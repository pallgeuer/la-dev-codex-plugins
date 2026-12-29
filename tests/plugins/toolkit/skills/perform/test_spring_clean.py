"""Portable maintenance payload, provenance and read-only regression tests."""

import datetime
import importlib.util
import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[5]
PAYLOAD = ROOT / "docs/guides/computer_workspace/templates"
CHECKER = PAYLOAD / "automation/scripts/spring-clean/status.py"
SPEC = importlib.util.spec_from_file_location("workspace_spring_clean", CHECKER)
assert SPEC is not None
assert SPEC.loader is not None
STATUS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STATUS)


class Workspace:
    """Own one disposable repository and its explicit test policy."""

    def __init__(self, path):
        self.path = path
        self.path.mkdir()
        self.git("init", "--quiet")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.write(".gitignore", "/local/*\n!/local/README.md\nignored.md\n")
        self.policy = json.loads((PAYLOAD / "config/agents.json").read_text())
        self.policy["spring_clean"]["word_change_threshold"] = 10
        self.save_policy()
        self.state = {"tracking_started": "2026-01-31", "tracking_record": "history/setup.md", "last_completed": None, "completion_record": None}
        self.save_state()
        self.write("history/setup.md", "# Verified setup\n")

    def git(self, *args):
        environment = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        return subprocess.check_output(["git", "-C", str(self.path), *args], env=environment, stderr=subprocess.PIPE)

    def write(self, name, text):
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def save_policy(self):
        self.write("config/agents.json", json.dumps(self.policy))

    def save_state(self):
        self.write(self.policy["spring_clean"]["task_file"], "# Permanent task\n\n```json\n" + json.dumps(self.state) + "\n```\n")

    def commit(self, message):
        self.git("add", "--all")
        self.git("commit", "--quiet", "-m", message)
        return self.git("rev-parse", "HEAD").decode().strip()

    def check(self, date="2026-02-01"):
        return STATUS.check(self.path, STATUS.parse_date(date))


@pytest.fixture
def workspace(tmp_path):
    return Workspace(tmp_path / "workspace with spaces")


def test_unborn_setup_has_calendar_without_invented_cleanup(workspace):
    result = workspace.check()
    assert result["last_completed"] is None
    assert result["baseline_kind"] == "setup"
    assert result["baseline_status"] == "pending"
    assert result["volume"] is None
    assert result["status"] == "unknown"
    assert result["calendar_due"] == "2026-07-31"
    assert workspace.check("2026-07-31")["reasons"] == ["calendar"]


def test_setup_commit_establishes_word_baseline(workspace):
    birth = workspace.commit("verified setup")
    result = workspace.check()
    assert result["baseline_commit"] == birth
    assert result["status"] == "not_due"
    assert result["volume"]["changed_words"] == 0


@pytest.mark.parametrize(("date", "expected"), [("2026-07-30", "not_due"), ("2026-07-31", "due"), ("2026-08-01", "due")])
def test_setup_calendar_boundary(workspace, date, expected):
    workspace.commit("verified setup")
    assert workspace.check(date)["status"] == expected


def test_duplicate_document_counts_only_the_extra_copy(workspace):
    workspace.write("original.md", "one two three")
    workspace.commit("setup")
    (workspace.path / "original.md").rename(workspace.path / "moved.md")
    workspace.write("duplicate.md", "one two three")
    metric = workspace.check()["volume"]
    assert (metric["added_words"], metric["removed_words"]) == (3, 0)


def test_cleanup_supersedes_setup_without_changing_initialization(workspace):
    workspace.commit("setup")
    workspace.state.update(last_completed="2026-02-01", completion_record="history/cleanup.md")
    workspace.save_state()
    workspace.write("history/cleanup.md", "# Actual cleanup\n")
    birth = workspace.commit("verified cleanup")
    result = workspace.check()
    assert result["baseline_kind"] == "cleanup"
    assert result["last_completed"] == "2026-02-01"
    assert result["calendar_due"] == "2026-08-01"
    assert result["baseline_commit"] == birth
    assert json.loads((workspace.path / "tasks/workspace/spring-clean.md").read_text().split("```json\n")[1].split("```", 1)[0])["tracking_started"] == "2026-01-31"


def test_legacy_completed_state_keeps_original_provenance(workspace):
    workspace.state = {"last_completed": "2026-01-31", "completion_record": "history/setup.md"}
    workspace.save_state()
    birth = workspace.commit("legacy cleanup")
    result = workspace.check()
    assert result["baseline_kind"] == "cleanup"
    assert result["baseline_commit"] == birth
    assert result["calendar_due"] == "2026-07-31"


def test_record_edits_consolidation_and_readdition_keep_first_birth(workspace):
    birth = workspace.commit("setup")
    workspace.write("history/setup.md", "# Expanded setup evidence\n")
    workspace.commit("edit receipt")
    (workspace.path / "history/setup.md").rename(workspace.path / "history/consolidated.md")
    workspace.commit("consolidate receipt")
    assert workspace.check()["baseline_commit"] == birth
    workspace.write("history/setup.md", "# Reintroduced historical path\n")
    workspace.commit("reintroduce path")
    assert workspace.check()["baseline_commit"] == birth


@pytest.mark.parametrize(("count", "expected"), [(9, "not_due"), (10, "due")])
def test_configured_word_boundary_and_reversion(workspace, count, expected):
    workspace.commit("setup")
    workspace.write("new.md", "word " * count)
    assert workspace.check()["status"] == expected
    (workspace.path / "new.md").unlink()
    assert workspace.check()["status"] == "not_due"


def test_alternate_task_config_and_depth_are_explicit(workspace, tmp_path):
    workspace.policy["spring_clean"].update(task_file="followups/permanent.md", interval_months=1, word_change_threshold=3)
    workspace.save_state()
    workspace.write("policy/chosen.json", json.dumps(workspace.policy))
    workspace.commit("setup")
    workspace.write("new.md", "one two three")
    result = STATUS.check(workspace.path, STATUS.parse_date("2026-02-28"), "policy/chosen.json")
    assert result["reasons"] == ["word_volume", "calendar"]
    copied = tmp_path / "unrelated" / "nested" / "tools" / "status.py"
    copied.parent.mkdir(parents=True)
    copied.write_bytes(CHECKER.read_bytes())
    completed = subprocess.run(
        [sys.executable, "-B", str(copied), "--repo", str(workspace.path), "--config", "policy/chosen.json", "--as-of", "2026-02-28", "--json"],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(completed.stdout)["reasons"] == ["word_volume", "calendar"]


@pytest.mark.parametrize(
    "state_change",
    [{"tracking_started": "2027-01-01"}, {"tracking_record": "../outside.md"}, {"last_completed": "2026-01-30", "completion_record": "history/cleanup.md"}, {"last_completed": "2026-02-01"}],
)
def test_invalid_or_inconsistent_tracking_is_rejected(workspace, state_change):
    workspace.state.update(state_change)
    workspace.save_state()
    with pytest.raises((ValueError, TypeError)):
        workspace.check()


@pytest.mark.parametrize("replacement", ['{"version":1,"version":1}', "{}", '{"version":2}'])
def test_bad_policy_is_unknown_without_content_disclosure(workspace, replacement, capsys):
    workspace.write("config/agents.json", replacement)
    assert STATUS.main(["--repo", str(workspace.path), "--json"]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "unknown"
    assert "baseline_commit" not in result
    assert replacement not in result["error"]


def test_symlink_policy_and_task_are_rejected(workspace):
    original = workspace.path / "config/agents.json"
    original.rename(workspace.path / "config/original.json")
    original.symlink_to("original.json")
    with pytest.raises(ValueError, match="configuration must be a regular repository file"):
        workspace.check()
    original.unlink()
    (workspace.path / "config/original.json").rename(original)
    task = workspace.path / "tasks/workspace/spring-clean.md"
    target = task.with_name("original.md")
    task.rename(target)
    task.symlink_to(target.name)
    assert task.resolve(strict=True) == target
    with pytest.raises(ValueError, match="recurrence task must be a regular repository file"):
        workspace.check()


def test_checker_preserves_files_index_and_modes(workspace):
    workspace.commit("setup")
    workspace.write("new.md", "one two")
    before = {p.relative_to(workspace.path): (p.read_bytes(), p.stat().st_mode, p.stat().st_mtime_ns) for p in workspace.path.rglob("*") if p.is_file()}
    workspace.check()
    after = {p.relative_to(workspace.path): (p.read_bytes(), p.stat().st_mode, p.stat().st_mtime_ns) for p in workspace.path.rglob("*") if p.is_file()}
    assert before == after


def test_normalization_and_excluded_inputs(workspace, tmp_path):
    workspace.write("notes.md", "[Visible](old)\n\n`KEEP`\n")
    workspace.commit("setup")
    workspace.write("notes.md", "[Visible](new)   \n\n`KEEP`\n")
    workspace.write("local/private.md", "secret " * 50)
    workspace.write("ignored.md", "ignored " * 50)
    workspace.write("binary.md", "a\x00b")
    external = tmp_path / "outside.md"
    external.write_text("outside " * 50)
    (workspace.path / "external.md").symlink_to(external)
    assert workspace.check()["volume"]["changed_words"] == 0
    (workspace.path / "notes.md").rename(workspace.path / "moved.md")
    assert workspace.check()["volume"]["changed_words"] == 0


@pytest.mark.parametrize(("source", "months", "expected"), [("2023-08-31", 6, "2024-02-29"), ("2024-08-31", 6, "2025-02-28")])
def test_calendar_clamps_month_end(source, months, expected):
    assert STATUS.add_months(datetime.datetime.strptime(source, "%Y-%m-%d").date(), months).isoformat() == expected


def test_staged_unstaged_and_untracked_changes_are_net(workspace):
    workspace.write("one.md", "one two three\n")
    workspace.write("two.md", "four five\n")
    workspace.commit("setup")
    workspace.write("one.md", "one two three staged\n")
    workspace.git("add", "one.md")
    workspace.write("one.md", "one two three staged unstaged\n")
    workspace.write("two.md", "four\n")
    workspace.write("untracked.md", "new words\n")
    metric = workspace.check()["volume"]
    assert (metric["added_words"], metric["removed_words"]) == (4, 1)


def test_reference_ids_destinations_and_whitespace_are_normalized(workspace):
    workspace.write("one.md", '[Visible](<old name.md>) [Other][a]\n\n[a]: https://old.invalid "title"\n<https://old.invalid>\n')
    workspace.commit("setup")
    (workspace.path / "one.md").unlink()
    workspace.write("moved.md", '[Visible](new(path).md "tooltip")   [Other][b]\n\n[b]: https://new.invalid\n<https://new.invalid>\n')
    assert workspace.check()["volume"]["changed_words"] == 0


def test_labels_and_code_changes_count():
    old = STATUS.words("[Old](target) `https://old.invalid`\n```md\n[code](old)\n```")
    new = STATUS.words("[New](other) `https://new.invalid`\n```md\n[code](new)\n```")
    metric = STATUS.volume({"x": old}, {"x": new})
    assert (metric["added_words"], metric["removed_words"]) == (3, 3)


def test_action_prose_counts_without_flags_or_formatting(workspace):
    name = ".codex/toolkit_perform_actions/actions.json"
    data = {"actions": {"fixture": {"agnostic": {"prompt": "alpha beta", "no_edits": True}}}}
    workspace.write(name, json.dumps(data))
    workspace.commit("setup")
    data["actions"]["fixture"]["agnostic"]["no_edits"] = False
    workspace.write(name, json.dumps(data, indent=2))
    assert workspace.check()["volume"]["changed_words"] == 0
    data["actions"]["fixture"]["agnostic"]["prompt"] += " gamma"
    workspace.write(name, json.dumps(data))
    assert workspace.check()["volume"]["changed_words"] == 1


def test_missing_receipt_without_history_is_unavailable(workspace):
    (workspace.path / "history/setup.md").unlink()
    result = workspace.check()
    assert result["baseline_status"] == "unavailable"
    assert result["status"] == "unknown"


def test_shallow_boundary_is_not_a_false_birth(workspace, tmp_path):
    workspace.commit("setup")
    workspace.write("later.md", "later")
    workspace.commit("later")
    clone = tmp_path / "shallow"
    subprocess.check_output(["git", "clone", "--quiet", "--depth", "1", "--no-local", str(workspace.path), str(clone)], stderr=subprocess.PIPE)
    result = STATUS.check(clone, STATUS.parse_date("2026-02-01"))
    assert result["baseline_status"] == "unavailable"
    assert result["volume"] is None


def test_edited_tracked_rename_uses_git_mapping(workspace):
    workspace.write("old.md", "one\ntwo\nthree\nfour\nfive\nsix\nseven\neight\nnine\nten\n")
    workspace.commit("setup")
    workspace.git("mv", "old.md", "renamed.md")
    workspace.write("renamed.md", "one\ntwo\nthree\nfour\nfive\nsix\nseven\neight\nnine\neleven\n")
    result = workspace.check()
    assert len(STATUS.rename_pairs(workspace.path, result["baseline_commit"])) == 1
    assert result["volume"]["changed_words"] == 2


@pytest.mark.parametrize("metadata", ["{broken", '{"last_completed":"2026-01-31","last_completed":"2026-01-31","completion_record":"history/setup.md"}'])
def test_invalid_metadata_is_bounded_unknown_error(workspace, metadata, capsys):
    workspace.write("tasks/workspace/spring-clean.md", "```json\n" + metadata + "\n```\n")
    assert STATUS.main(["--repo", str(workspace.path), "--json"]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "unknown"
    assert metadata not in result["error"]


@pytest.mark.parametrize("keep_original", [False, True])
def test_split_counts_new_headings_and_edits(workspace, keep_original):
    """Preserve most of an ordinary split across changed and new paths."""
    first = "\n".join("section{}".format(i) for i in range(100))
    second = "\n".join("detail{}".format(i) for i in range(100))
    workspace.write("guide.md", first + "\n" + second + "\n")
    workspace.commit("setup")
    if keep_original:
        workspace.write("guide.md", first + "\n")
    else:
        (workspace.path / "guide.md").unlink()
        workspace.write("guide-part-one.md", first + "\n")
        workspace.git("add", "guide-part-one.md")
    workspace.write("guide-part-two.md", "# Part Two\n" + second.replace("detail50", "revised") + "\n")

    result = workspace.check()["volume"]
    assert (result["added_words"], result["removed_words"]) == (3, 1)


def test_split_leaves_copies_and_ambiguous_destinations_counted():
    """Only unambiguous transfers of removed text are credited."""
    words = tuple("word{}".format(i) for i in range(80))
    old = {"original.md": words}
    new = {"original.md": words, "copy.md": words}
    assert STATUS.volume(old, new)["changed_words"] == 80

    old = {"removed.md": words}
    new = {"part-one.md": ("first", *words[:40]), "part-two.md": ("second", *words[:40])}
    assert STATUS.volume(old, new)["changed_words"] == 162


@pytest.mark.parametrize(("length", "changed"), [(31, 63), (32, 1)])
def test_split_requires_substantial_span(length, changed):
    prefix = ("unchanged",) * 40
    moved = tuple("word{}".format(i) for i in range(length))
    old = {"original.md": prefix + moved}
    new = {"original.md": prefix, "part.md": ("heading", *moved)}
    assert STATUS.volume(old, new)["changed_words"] == changed


def test_split_credits_nonoverlapping_words():
    words = tuple("word{}".format(i) for i in range(160))
    old = {"original.md": words}
    new = {"part-one.md": words[:80], "part-two.md": words[79:]}
    metric = STATUS.volume(old, new)
    assert (metric["added_words"], metric["removed_words"]) == (2, 1)


def test_split_credits_passage_around_one_retained_word():
    prefix = ("prefix",)
    passage = tuple("word{}".format(i) for i in range(60))
    old = {"original.md": prefix + passage}
    new = {"original.md": prefix + passage[30:31], "part.md": passage}
    metric = STATUS.volume(old, new)
    assert (metric["added_words"], metric["removed_words"]) == (1, 0)


def test_split_preserves_same_path_before_matching_exact_move():
    passage = tuple("word{}".format(i) for i in range(60))
    prefix = ("prefix",)
    old = {"original.md": prefix + passage, "reference.md": passage}
    new = {"original.md": prefix, "reference.md": (*passage, "edit"), "part.md": passage}
    metric = STATUS.volume(old, new)
    assert (metric["added_words"], metric["removed_words"]) == (1, 0)


def test_exact_swap_counts_no_changes(workspace):
    first = "# Procedure\nalpha beta\n"
    second = "# Procedure\ngamma delta\n"
    workspace.write("first.md", first)
    workspace.write("second.md", second)
    workspace.commit("setup")
    workspace.write("first.md", second)
    workspace.write("second.md", first)

    metric = workspace.check()["volume"]
    assert (metric["added_words"], metric["removed_words"]) == (0, 0)


def test_exact_overwrite_counts_only_displaced_text(workspace):
    workspace.write("source.md", "# Procedure\nkeep this\n")
    workspace.write("destination.md", "# Procedure\nremove these words\n")
    workspace.commit("setup")
    (workspace.path / "source.md").replace(workspace.path / "destination.md")
    workspace.git("add", "--all")

    metric = workspace.check()["volume"]
    assert (metric["added_words"], metric["removed_words"]) == (0, 4)


@pytest.mark.parametrize("reuse_source", [False, True])
def test_exact_relocation_chain_preserves_both_documents(reuse_source):
    first = ("topic", "alpha")
    second = ("topic", "beta")
    before = {"first.md": first, "second.md": second}
    after = {"second.md": first, "third.md": second}
    if reuse_source:
        after["first.md"] = ("replacement",)

    metric = STATUS.volume(before, after)
    assert (metric["added_words"], metric["removed_words"]) == (int(reuse_source), 0)


def test_exact_copy_from_edited_source_counts_as_new_text():
    passage = ("topic", "alpha")
    before = {"source.md": passage}
    after = {"source.md": (*passage, "edit"), "copy.md": passage}

    metric = STATUS.volume(before, after)
    assert (metric["added_words"], metric["removed_words"]) == (3, 0)
