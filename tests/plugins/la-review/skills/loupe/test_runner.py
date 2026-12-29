"""Tests for the Loupe reviewer runner."""

import errno
import importlib.util
import io
import json
import os
import pathlib
import shlex
import shutil
import signal
import subprocess
import sys
import time
from types import ModuleType, SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Sequence

import pytest

RUNNER_PATH = pathlib.Path(__file__).resolve().parents[5] / "plugins" / "la-review" / "skills" / "loupe" / "scripts" / "run_reviewers.py"
RESULT_READER_PATH = RUNNER_PATH.with_name("read_review_results.py")
DEFAULT_SCOPE = "uncommitted changes (staged + unstaged + untracked)"


def load_loupe_runner(path: pathlib.Path = RUNNER_PATH) -> ModuleType:
    """Load the source or copied Loupe runner as an importable module."""
    spec = importlib.util.spec_from_file_location("loupe_run_reviewers", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.__dict__["PROCESS_TERMINATION_SECONDS"] = 0.05
    return module


def executable_availability(*available_executables: str) -> Callable[[str], bool]:
    """Return an availability probe for selected executable names."""
    return lambda executable: executable in available_executables


def unexpected_executable_probe(_executable: str) -> bool:
    """Fail if invalid configuration reaches executable launch planning."""
    raise AssertionError("reviewer launch planning should not run")


def test_parse_args_requires_review_scope() -> None:
    """Require callers to pass explicit review scope text."""
    runner = load_loupe_runner()

    with pytest.raises(SystemExit) as exc_info:
        runner.parse_args([])

    assert exc_info.value.code == 2


def test_artifact_only_requires_an_output_path(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject a silent launch that has nowhere to write its results."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", unexpected_executable_probe)

    with pytest.raises(SystemExit) as exc_info:
        runner.main(["--artifact-only", "scope"])

    assert exc_info.value.code == 2


def test_parse_args_rejects_blank_review_scope() -> None:
    """Reject blank scope values instead of substituting a default."""
    runner = load_loupe_runner()

    for scope in ("", "   "):
        with pytest.raises(SystemExit) as exc_info:
            runner.parse_args([scope])

        assert exc_info.value.code == 2


def test_parse_args_rejects_multiple_review_scope_arguments() -> None:
    """Require the review scope to be passed as one shell-quoted argument."""
    runner = load_loupe_runner()

    with pytest.raises(SystemExit) as exc_info:
        runner.parse_args(["uncommitted", "changes"])

    assert exc_info.value.code == 2


@pytest.mark.parametrize("timeout", ["-1", "nan", "NaN", "inf", "-inf", "Infinity"])
def test_parse_args_rejects_negative_and_nonfinite_timeouts(timeout: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject timeout values that cannot produce a finite deadline or strict JSON."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", unexpected_executable_probe)

    with pytest.raises(SystemExit) as exc_info:
        runner.main(["--dry-run", "--timeout-seconds", timeout, "configured scope"], environment={})

    assert exc_info.value.code == 2


def test_parse_args_accepts_zero_timeout() -> None:
    """Preserve zero as an immediate reviewer timeout."""
    runner = load_loupe_runner()

    args = runner.parse_args(["--timeout-seconds", "0", "configured scope"], environment={})

    assert args.timeout_seconds == 0


def test_dry_run_uses_expected_json_shape_and_reviewer_commands(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Emit dry-run reviewer names and commands using the public JSON keys."""
    runner = load_loupe_runner()
    session_id = "11111111-2222-4333-8444-555555555555"
    monkeypatch.setattr(runner, "executable_is_available", executable_availability("claude", "codex"))
    monkeypatch.setattr(runner.uuid, "uuid4", lambda: session_id)

    exit_code = runner.main(["--dry-run", "uncommitted changes"], environment={})

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert list(payload) == ["review_scope", "git_root", "timeout_seconds", "reviewers"]
    assert payload["review_scope"] == "uncommitted changes"
    assert payload["timeout_seconds"] == 1800
    assert [list(reviewer) for reviewer in payload["reviewers"]] == [
        ["reviewer_name", "launched_command", "session_id", "session_log_path"],
        ["reviewer_name", "launched_command", "session_id", "session_log_path"],
        ["reviewer_name", "launched_command", "session_id", "session_log_path"],
        ["reviewer_name", "launched_command", "session_id", "session_log_path"],
    ]
    assert payload["reviewers"] == [
        {
            "reviewer_name": "Claude Code Review",
            "launched_command": runner.CLAUDE_COMMAND_TEMPLATE.format(
                prompt=runner.shlex.quote(runner.CODE_REVIEW_COMMAND_PROMPT_TEMPLATE.format(review_scope="uncommitted changes", review_policy=runner.REVIEW_POLICY, review_note=runner.REVIEW_NOTE)),
                reasoning_effort="medium",
                session_id=runner.shlex.quote(session_id),
            ),
            "session_id": session_id,
            "session_log_path": runner.claude_session_log_path({}, payload["git_root"], session_id),
        },
        {
            "reviewer_name": "Codex Review",
            "launched_command": runner.CODEX_COMMAND_TEMPLATE.format(
                prompt=runner.shlex.quote(runner.REVIEW_COMMAND_PROMPT_TEMPLATE.format(review_scope="uncommitted changes", review_policy=runner.REVIEW_POLICY, review_note=runner.REVIEW_NOTE)),
                reasoning_effort="high",
            ),
            "session_id": None,
            "session_log_path": None,
        },
        {
            "reviewer_name": "Codex Correctness",
            "launched_command": runner.CODEX_COMMAND_TEMPLATE.format(
                prompt=runner.shlex.quote(runner.CORRECTNESS_REVIEW_PROMPT_TEMPLATE.format(review_scope="uncommitted changes", review_policy=runner.REVIEW_POLICY, review_note=runner.REVIEW_NOTE)),
                reasoning_effort="high",
            ),
            "session_id": None,
            "session_log_path": None,
        },
        {
            "reviewer_name": "Codex Design",
            "launched_command": runner.CODEX_COMMAND_TEMPLATE.format(
                prompt=runner.shlex.quote(runner.DESIGN_REVIEW_PROMPT_TEMPLATE.format(review_scope="uncommitted changes", review_policy=runner.REVIEW_POLICY, review_note=runner.REVIEW_NOTE)),
                reasoning_effort="high",
            ),
            "session_id": None,
            "session_log_path": None,
        },
    ]
    assert runner.REVIEW_SKILL_PROHIBITION in payload["reviewers"][2]["launched_command"]
    assert runner.REVIEW_SKILL_PROHIBITION in payload["reviewers"][3]["launched_command"]
    assert all(runner.VALIDATION_RECOVERY in reviewer["launched_command"] for reviewer in payload["reviewers"])
    assert "CODEX_DING_SILENT=1" not in shlex.split(payload["reviewers"][0]["launched_command"])
    for reviewer in payload["reviewers"][1:]:
        argv = shlex.split(reviewer["launched_command"])
        assert argv[:-1] == [
            "CODEX_DING_SILENT=1",
            "codex",
            "exec",
            "--cd",
            "$(git rev-parse --show-toplevel)",
            "--ephemeral",
            "--sandbox",
            "workspace-write",
            "-c",
            'model_reasoning_effort="high"',
            "-c",
            'approval_policy="on-request"',
            "-c",
            'approvals_reviewer="auto_review"',
            "--json",
        ]
        assert payload["review_scope"] in argv[-1]


def test_environment_effort_overrides_apply_by_provider_and_reviewer(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Apply reviewer environment values over provider values and provider values over built-in defaults."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", executable_availability("claude", "codex"))
    environment = {
        "LOUPE_EFFORT_CLAUDE": "low",
        "LOUPE_EFFORT_CLAUDE_CODE_REVIEW": "high",
        "LOUPE_EFFORT_CODEX": "medium",
        "LOUPE_EFFORT_CODEX_DESIGN": "ultra",
    }

    exit_code = runner.main(["--dry-run", "configured scope"], environment=environment)

    assert exit_code == 0
    commands = [reviewer["launched_command"] for reviewer in json.loads(capsys.readouterr().out)["reviewers"]]
    assert "--effort high" in commands[0]
    assert "model_reasoning_effort='\"medium\"'" in commands[1]
    assert "model_reasoning_effort='\"medium\"'" in commands[2]
    assert "model_reasoning_effort='\"ultra\"'" in commands[3]


def test_cli_effort_overrides_win_by_layer_and_later_values(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Prefer CLI reviewer and provider values over environment values, with the final duplicate winning."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", executable_availability("claude", "codex"))
    environment = {
        "LOUPE_EFFORT_CODEX_CORRECTNESS": "ultra",
        "LOUPE_EFFORT_CODEX_DESIGN": "max",
    }

    exit_code = runner.main(
        [
            "--dry-run",
            "--effort",
            "codex=low",
            "--effort",
            "codex-correctness=xhigh",
            "--effort",
            "codex-correctness=high",
            "configured scope",
        ],
        environment=environment,
    )

    assert exit_code == 0
    commands = [reviewer["launched_command"] for reviewer in json.loads(capsys.readouterr().out)["reviewers"]]
    assert "--effort medium" in commands[0]
    assert "model_reasoning_effort='\"low\"'" in commands[1]
    assert "model_reasoning_effort='\"high\"'" in commands[2]
    assert "model_reasoning_effort='\"low\"'" in commands[3]


def test_every_builtin_reviewer_has_stable_effort_configuration_keys() -> None:
    """Expose provider-wide and reviewer-specific keys and environment variables for every built-in reviewer."""
    runner = load_loupe_runner()

    key_providers = runner.effort_key_providers(runner.REVIEWERS)

    assert {key: provider.provider_key for key, provider in key_providers.items()} == {
        "claude": "claude",
        "codex": "codex",
        "claude-code-review": "claude",
        "codex-review": "codex",
        "codex-correctness": "codex",
        "codex-design": "codex",
    }
    assert {key: runner.effort_environment_variable(key) for key in key_providers} == {
        "claude": "LOUPE_EFFORT_CLAUDE",
        "codex": "LOUPE_EFFORT_CODEX",
        "claude-code-review": "LOUPE_EFFORT_CLAUDE_CODE_REVIEW",
        "codex-review": "LOUPE_EFFORT_CODEX_REVIEW",
        "codex-correctness": "LOUPE_EFFORT_CODEX_CORRECTNESS",
        "codex-design": "LOUPE_EFFORT_CODEX_DESIGN",
    }
    assert "--effort medium" in runner.REVIEWERS[0].build_command("configured scope", session_id="11111111-2222-4333-8444-555555555555")
    assert all("model_reasoning_effort='\"high\"'" in reviewer.build_command("configured scope") for reviewer in runner.REVIEWERS[1:])


def test_persistent_reviewer_requires_assigned_session_id() -> None:
    """Reject commands that would launch a persistent reviewer without its assigned identity."""
    runner = load_loupe_runner()

    with pytest.raises(ValueError, match="requires a session ID"):
        runner.REVIEWERS[0].build_command("configured scope")


def test_claude_session_log_path_uses_config_root_and_ascii_project_encoding(tmp_path: pathlib.Path) -> None:
    """Build Claude's documented transcript path from its config root, Git root, and session ID."""
    runner = load_loupe_runner()
    config_root = tmp_path / "claude state"
    git_root = "/work/Review repo.v1/\N{SNOWMAN}"

    path = runner.claude_session_log_path({"CLAUDE_CONFIG_DIR": str(config_root)}, git_root, "session-id")

    assert path == str(config_root / "projects" / "-work-Review-repo-v1--" / "session-id.jsonl")


def test_relative_claude_config_root_resolves_from_git_root() -> None:
    """Resolve a relative Claude config override from the reviewer's launch directory."""
    runner = load_loupe_runner()

    assert runner.claude_config_root({"CLAUDE_CONFIG_DIR": "state/claude"}, "/repo/root") == "/repo/root/state/claude"


def test_persistent_reviewer_launch_plan_assigns_session_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assign one UUID consistently to a persistent reviewer's command and transcript path."""
    runner = load_loupe_runner()
    session_id = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
    reviewer = runner.Reviewer("Persistent", "review --session {session_id} {prompt}", "{review_scope}", session_log_path=runner.claude_session_log_path)
    monkeypatch.setattr(runner.uuid, "uuid4", lambda: session_id)

    runs = runner.reviewer_launch_plan((reviewer,), "metadata scope", git_root="/repo/root", environment={"CLAUDE_CONFIG_DIR": "/config"})

    assert len(runs) == 1
    assert runs[0].session_id == session_id
    assert runs[0].session_log_path == "/config/projects/-repo-root/{}.jsonl".format(session_id)
    assert "--session {}".format(session_id) in runs[0].launched_command


def test_persistent_reviewer_keeps_session_metadata_on_launch_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Report a process launch failure and retain session metadata and the successful sibling."""
    runner = load_loupe_runner()
    session_id = "aaaaaaaa-bbbb-4ccc-8ddd-ffffffffffff"
    reviewer = runner.Reviewer(
        "Persistent",
        "review --session {session_id} {prompt}",
        "{review_scope}",
        required_executable="claude",
        session_log_path=runner.claude_session_log_path,
    )
    monkeypatch.setattr(runner, "executable_is_available", executable_availability("claude"))
    monkeypatch.setattr(runner.uuid, "uuid4", lambda: session_id)
    original_popen = subprocess.Popen

    def popen(command: Sequence[str], **kwargs: Any) -> Any:
        if command[:2] == ["bash", "-lc"] and command[2].startswith("review --session"):
            return original_popen([str(tmp_path / "missing-shell")], **kwargs)
        return original_popen(command, **kwargs)

    monkeypatch.setattr(runner.subprocess, "Popen", popen)
    sibling = runner.Reviewer("Sibling", "printf ok", "{review_scope}")
    assert runner.main(["metadata scope"], reviewers=(reviewer, sibling), environment={"CLAUDE_CONFIG_DIR": "/config"}) == 1
    result, sibling_result = json.loads(capsys.readouterr().out)["reviewers"]

    assert result["status"] == "launch_failed"
    assert result["return_code"] is None
    assert result["session_id"] == session_id
    assert result["session_log_path"] == runner.claude_session_log_path({"CLAUDE_CONFIG_DIR": "/config"}, runner.get_repo_root(), session_id)
    assert "missing-shell" in result["stderr"]
    assert sibling_result["status"] == "succeeded"


def test_reviewer_configuration_rejects_duplicate_and_colliding_keys() -> None:
    """Reject reviewer keys that would overwrite provider or reviewer configuration."""
    runner = load_loupe_runner()
    duplicate = (
        runner.Reviewer("First", "printf first", "{review_scope}", reviewer_key="same", provider=runner.CODEX_PROVIDER),
        runner.Reviewer("Second", "printf second", "{review_scope}", reviewer_key="same", provider=runner.CODEX_PROVIDER),
    )
    collision = (runner.Reviewer("Collision", "printf collision", "{review_scope}", reviewer_key="codex", provider=runner.CODEX_PROVIDER),)

    with pytest.raises(ValueError, match="duplicate or colliding"):
        runner.effort_key_providers(duplicate)
    with pytest.raises(ValueError, match="duplicate or colliding"):
        runner.effort_key_providers(collision)


def test_reviewer_configuration_rejects_invalid_provider_records() -> None:
    """Validate provider defaults, registration, and complete reviewer metadata."""
    runner = load_loupe_runner()
    invalid_default = runner.ReviewerProvider("invalid", "max", ("low", "high"), "codex", runner.CODEX_COMMAND_TEMPLATE, runner.capture_codex_review)
    unregistered = runner.ReviewerProvider("custom", "low", ("low",), "codex", runner.CODEX_COMMAND_TEMPLATE, runner.capture_codex_review)

    with pytest.raises(ValueError, match="default"):
        runner.effort_key_providers((), providers=(invalid_default,))
    with pytest.raises(ValueError, match="both reviewer_key and provider"):
        runner.effort_key_providers((runner.Reviewer("Incomplete", "printf incomplete", "{review_scope}", reviewer_key="incomplete"),))
    with pytest.raises(ValueError, match="unregistered"):
        runner.effort_key_providers((runner.Reviewer("Unknown", "printf unknown", "{review_scope}", reviewer_key="unknown", provider=unregistered),))


def test_unconfigured_custom_reviewer_remains_valid() -> None:
    """Allow custom reviewers that do not participate in effort configuration."""
    runner = load_loupe_runner()
    reviewer = runner.Reviewer("Custom", "printf custom", "{review_scope}")

    assert runner.resolve_reasoning_efforts((reviewer,), {}, {}) == {}
    assert runner.effort_key_providers((reviewer,))


@pytest.mark.parametrize(
    "assignment",
    [
        "broken",
        "=high",
        "codex=",
        "unknown=high",
        "claude=minimal",
        "codex=maximum",
    ],
)
def test_invalid_cli_effort_overrides_fail_before_launch(assignment: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject malformed, unknown, and provider-incompatible CLI effort overrides before probing executables."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", unexpected_executable_probe)

    with pytest.raises(SystemExit) as exc_info:
        runner.main(["--dry-run", "--effort", assignment, "configured scope"], environment={})

    assert exc_info.value.code == 2


@pytest.mark.parametrize(
    ("variable", "reasoning_effort"),
    [
        ("LOUPE_EFFORT_CODEX", ""),
        ("LOUPE_EFFORT_CODEX_DESIGN", "maximum"),
        ("LOUPE_EFFORT_CLAUDE_CODE_REVIEW", "minimal"),
    ],
)
def test_invalid_environment_effort_overrides_fail_before_launch(variable: str, reasoning_effort: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject blank and provider-incompatible environment defaults before probing executables."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", unexpected_executable_probe)

    with pytest.raises(SystemExit) as exc_info:
        runner.main(["--dry-run", "configured scope"], environment={variable: reasoning_effort})

    assert exc_info.value.code == 2


def test_dry_run_skips_claude_reviewers_when_claude_is_missing(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Omit Claude reviewers from dry-run output when the Claude CLI is unavailable."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", executable_availability("codex"))

    exit_code = runner.main(["--dry-run", "uncommitted changes"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert list(payload) == ["review_scope", "git_root", "timeout_seconds", "reviewers"]
    reviewer_names = [reviewer["reviewer_name"] for reviewer in payload["reviewers"]]
    assert reviewer_names == ["Codex Review", "Codex Correctness", "Codex Design"]
    assert all(not reviewer_name.startswith("Claude ") for reviewer_name in reviewer_names)


def test_dry_run_skips_codex_reviewers_when_codex_is_missing(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Omit Codex reviewers from dry-run output when the Codex CLI is unavailable."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", executable_availability("claude"))

    exit_code = runner.main(["--dry-run", "uncommitted changes"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert list(payload) == ["review_scope", "git_root", "timeout_seconds", "reviewers"]
    reviewer_names = [reviewer["reviewer_name"] for reviewer in payload["reviewers"]]
    assert reviewer_names == ["Claude Code Review"]


def test_dry_run_output_file_matches_stdout(capsys: pytest.CaptureFixture[str], tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Write the exact emitted dry-run JSON to the requested output file."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", executable_availability("claude", "codex"))
    output_path = tmp_path / "reviewers.json"

    exit_code = runner.main(["--dry-run", "--output", str(output_path), "uncommitted changes"])

    stdout = capsys.readouterr().out
    assert exit_code == 0
    assert output_path.read_text(encoding="utf-8") == stdout
    assert json.loads(stdout)["review_scope"] == "uncommitted changes"


def test_reviewer_launch_plan_uses_required_executable_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    """Filter reviewer runs by executable metadata instead of display name."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", lambda _executable: False)
    reviewers = (
        runner.Reviewer("Claude Local", "printf keep", "{review_scope}"),
        runner.Reviewer("Anthropic Review", "printf skip", "{review_scope}", required_executable="claude"),
    )

    runs = runner.reviewer_launch_plan(reviewers, "metadata scope")

    assert [run.reviewer.reviewer_name for run in runs] == ["Claude Local"]
    assert [run.launch_error for run in runs] == [None]


def test_reviewer_launch_plan_shares_executable_availability_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    """Probe a primary executable only once across reviewer roles."""
    runner = load_loupe_runner()
    checked_executables: List[str] = []

    def executable_is_available(executable: str) -> bool:
        checked_executables.append(executable)
        return True

    monkeypatch.setattr(runner, "executable_is_available", executable_is_available)
    reviewers = (
        runner.Reviewer("Primary Shared", "printf primary", "{review_scope}", required_executable="shared-tool"),
        runner.Reviewer("Second Shared", "printf helper", "{review_scope}", required_executable="shared-tool"),
    )

    runs = runner.reviewer_launch_plan(reviewers, "shared cache scope")

    assert [run.reviewer.reviewer_name for run in runs] == ["Primary Shared", "Second Shared"]
    assert [run.launch_error for run in runs] == [None, None]
    assert checked_executables == ["shared-tool"]


def test_executable_availability_uses_reviewer_launch_shell(monkeypatch: pytest.MonkeyPatch) -> None:
    """Probe executable availability through bash login-shell command resolution."""
    runner = load_loupe_runner()
    launched_commands: List[Sequence[str]] = []

    class CompletedProcess:
        returncode = 0

    def run(command: Sequence[str], **_kwargs: Any) -> CompletedProcess:
        launched_commands.append(command)
        return CompletedProcess()

    monkeypatch.setattr(runner.subprocess, "run", run)

    assert runner.executable_is_available("claude") is True
    assert launched_commands == [["bash", "-lc", "command -v claude"]]


def test_missing_claude_skips_claude_reviewers_before_launch(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Do not launch Claude reviewers when the Claude CLI is unavailable."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", executable_availability("codex"))
    reviewers = (
        runner.Reviewer("Claude Missing", "printf should-not-run; exit 9", "{review_scope}", required_executable="claude"),
        runner.Reviewer("Codex Local", "printf ok", "{review_scope}", required_executable="codex"),
    )

    exit_code = runner.main(["filtered scope"], reviewers=reviewers)

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert [reviewer["reviewer_name"] for reviewer in payload["reviewers"]] == ["Codex Local"]
    assert payload["reviewers"][0]["stdout"] == "ok"


def test_all_filtered_reviewers_return_nonzero_and_empty_payload(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail clearly when no configured reviewer can be launched."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", lambda _executable: False)
    reviewers = (runner.Reviewer("Anthropic Review", "printf should-not-run", "{review_scope}", required_executable="claude"),)

    exit_code = runner.main(["filtered scope"], reviewers=reviewers)

    captured = capsys.readouterr()
    assert exit_code == 1
    assert runner.NO_LAUNCHABLE_REVIEWERS_MESSAGE in captured.err
    payload = json.loads(captured.out)
    assert list(payload) == ["review_scope", "git_root", "timeout_seconds", "elapsed_seconds", "reviewers"]
    assert payload["reviewers"] == []


def test_dry_run_all_filtered_reviewers_return_nonzero_and_empty_payload(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail dry runs clearly when no configured reviewer can be launched."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner, "executable_is_available", lambda _executable: False)
    reviewers = (runner.Reviewer("Anthropic Review", "printf should-not-run", "{review_scope}", required_executable="claude"),)

    exit_code = runner.main(["--dry-run", "filtered scope"], reviewers=reviewers)

    captured = capsys.readouterr()
    assert exit_code == 1
    assert runner.NO_LAUNCHABLE_REVIEWERS_MESSAGE in captured.err
    payload = json.loads(captured.out)
    assert list(payload) == ["review_scope", "git_root", "timeout_seconds", "reviewers"]
    assert payload["reviewers"] == []


def test_failed_reviewer_produces_failed_status_and_nonzero_exit(capsys: pytest.CaptureFixture[str]) -> None:
    """Return nonzero when any reviewer command fails."""
    runner = load_loupe_runner()
    reviewers = (
        runner.Reviewer("success", "printf ok", "{review_scope}"),
        runner.Reviewer("failure", "printf problem >&2; exit 4", "{review_scope}"),
    )

    exit_code = runner.main(["failing scope"], reviewers=reviewers)

    assert exit_code == 1
    payload = json.loads(capsys.readouterr().out)
    success, failure = payload["reviewers"]
    assert success["status"] == "succeeded"
    assert success["return_code"] == 0
    assert failure["status"] == "failed"
    assert failure["return_code"] == 4
    assert failure["stderr"] == "problem"


def codex_item(item_type: str, **fields: Any) -> Dict[str, Any]:
    """Build a completed item in the Codex exec JSONL format."""
    return {"type": "item.completed", "item": {"type": item_type, **fields}}


def write_reviewer_events(path: pathlib.Path, *events: Dict[str, Any]) -> None:
    """Write the JSONL sequence a fixture reviewer executable will emit."""
    path.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")


def claude_message(role: str, *blocks: Dict[str, Any], **fields: Any) -> Dict[str, Any]:
    """Build a Claude message containing completed content blocks."""
    return {"type": role, "message": {"content": list(blocks)}, **fields}


def fixture_command(source: str) -> str:
    """Run a local Python fixture through the review command template."""
    return " ".join(shlex.quote(argument) for argument in (sys.executable, "-c", source)).replace("{", "{{").replace("}", "}}")


@pytest.mark.parametrize("failed_provider", [None, "codex", "claude"])
def test_blocked_validation_and_partial_recovery(
    failed_provider: Optional[str], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, isolated_cwd: pathlib.Path, tmp_path: pathlib.Path
) -> None:
    """Exercise mixed-provider review with a blocked check and optional early exit."""
    runner = load_loupe_runner()
    subprocess.run(["git", "init", "-q"], cwd=isolated_cwd, check=True)
    completion = isolated_cwd / "completion.sh"
    completion.write_text('#!/usr/bin/env bash\nname="alpha archive"\nCOMPREPLY+=($name)\n', encoding="utf-8")
    diff_path = tmp_path / "review.diff"
    subprocess.run([str(RUNNER_PATH.with_name("collect_review_diff.py")), DEFAULT_SCOPE, "--output", str(diff_path)], cwd=isolated_cwd, check=True, stdout=subprocess.PIPE)
    assert "+COMPREPLY+=($name)" in diff_path.read_text(encoding="utf-8")

    candidate = "completion.sh:3 splits collection names that contain spaces."
    progress = "Checking other collection names."
    coverage = "Bash syntax passed. The host-layout check was skipped because the fixture was unavailable. Host-backed completion remains unverified."
    check = "test -d .fixture-host/dev/disk/by-uuid"
    blocked = codex_item("command_execution", command=check, status="completed", exit_code=1, aggregated_output="")
    completed_events = tmp_path / "completed.jsonl"
    write_reviewer_events(
        completed_events,
        blocked,
        codex_item("agent_message", text=progress, phase="commentary"),
        codex_item("agent_message", text=candidate + "\n" + coverage, phase="final_answer"),
        {"type": "turn.completed"},
    )
    incomplete_events = tmp_path / "incomplete.jsonl"
    turn_error = "Provider stream disconnected."
    write_reviewer_events(
        incomplete_events,
        blocked,
        codex_item("agent_message", text=candidate, phase="partial_answer"),
        codex_item("agent_message", text=progress, phase="commentary"),
        {"type": "turn.failed", "error": {"message": turn_error}},
    )
    with incomplete_events.open("a", encoding="utf-8") as output:
        output.write('{"type":"item.completed"')

    claude_events = tmp_path / "claude.jsonl"
    denial = {"tool_use_id": "denied", "tool_name": "Bash"}
    claude_messages = [
        claude_message("assistant", {"type": "tool_use", "id": "layout", "name": "Bash", "input": {"command": check}}),
        claude_message("user", {"type": "tool_result", "tool_use_id": "layout", "is_error": True, "content": [{"type": "text", "text": "Host fixture unavailable."}]}),
        claude_message("assistant", {"type": "text", "text": candidate}),
        claude_message("assistant", {"type": "text", "text": progress}),
        {"type": "system", "subtype": "permission_denied", **denial, "message": "Permission denied."},
    ]
    terminal: Dict[str, Any]
    if failed_provider == "claude":
        terminal = {"type": "result", "subtype": "error_during_execution", "is_error": True, "num_turns": 2, "errors": [turn_error]}
    else:
        terminal = {"type": "result", "subtype": "success", "is_error": False, "num_turns": 2, "result": candidate + "\n" + coverage}
    terminal["permission_denials"] = [{**denial, "tool_input": {"command": "fixture-only-tool"}}]
    write_reviewer_events(claude_events, *claude_messages, terminal)
    if failed_provider == "claude":
        with claude_events.open("a", encoding="utf-8") as output:
            output.write('{"type":"assistant"')

    fixture_bin = tmp_path / "bin"
    fixture_bin.mkdir()
    git = shutil.which("git")
    assert git is not None
    (fixture_bin / "git").symlink_to(git)
    codex = fixture_bin / "codex"
    failure_branch = "  /bin/cat {}; exit 23\n".format(shlex.quote(str(incomplete_events))) if failed_provider == "codex" else ""
    codex.write_text(
        "#!/bin/sh\n"
        '[ "$1" = exec ] && [ "$2" = --cd ] && [ "$4" = --ephemeral ] && [ "$5" = --sandbox ] && [ "$6" = workspace-write ] || exit 99\n'
        "effort=$8\n"
        "shift 8\n"
        """[ "$1" = -c ] && [ "$2" = 'approval_policy="on-request"' ] && [ "$3" = -c ] && [ "$4" = 'approvals_reviewer="auto_review"' ] && [ "$5" = --json ] || exit 99\n"""
        """if [ "$effort" = 'model_reasoning_effort="low"' ]; then\n"""
        "{}"
        "  :\n"
        "fi\n"
        "exec /bin/cat {}\n".format(failure_branch, shlex.quote(str(completed_events))),
        encoding="utf-8",
    )
    codex.chmod(0o755)
    claude = fixture_bin / "claude"
    claude.write_text(
        "#!/bin/sh\n"
        '[ "$1" = -p ] && [ "$2" = --session-id ] && [ "$4" = --permission-mode ] && [ "$5" = auto ] && [ "$8" = --output-format ] && [ "$9" = stream-json ] && [ "${{10}}" = --verbose ] || exit 99\n'
        "/bin/cat {}\n"
        "exit {}\n".format(shlex.quote(str(claude_events)), 24 if failed_provider == "claude" else 0),
        encoding="utf-8",
    )
    claude.chmod(0o755)
    bash_env = tmp_path / "bash-env"
    bash_env.write_text("export PATH={}\n".format(shlex.quote(str(fixture_bin))), encoding="utf-8")
    monkeypatch.setenv("BASH_ENV", str(bash_env))

    output_path = tmp_path / "reviewers.json"
    exit_code = runner.main(["--effort", "codex-design=low", "--output", str(output_path), DEFAULT_SCOPE], environment={})

    stdout = capsys.readouterr().out
    assert exit_code == int(failed_provider is not None)
    assert output_path.read_text(encoding="utf-8") == stdout
    claude_review, review, correctness, design = json.loads(stdout)["reviewers"]
    for completed in (review, correctness) if failed_provider == "codex" else (review, correctness, design):
        assert completed["status"] == "succeeded"
        assert completed["return_code"] == 0
        assert completed["stdout"] == candidate + "\n" + coverage
        assert completed["partial_messages"] == []
        assert completed["diagnostics"][0]["command"] == check
        assert completed["diagnostics"][0]["exit_code"] == 1
    if failed_provider == "codex":
        assert design["status"] == "failed"
        assert design["return_code"] == 23
        assert design["stdout"] == ""
        assert design["partial_messages"] == [candidate, progress]
        assert design["diagnostics"][0]["command"] == check
        assert {"type": "turn.failed", "message": turn_error} in design["diagnostics"]
        assert {"type": "capture", "invalid_event_count": 1} in design["diagnostics"]

    tool_error, permission_denied, *other_diagnostics = claude_review["diagnostics"]
    assert tool_error["type"] == "tool_error"
    assert tool_error["command"] == check
    assert tool_error["exit_code"] is None
    assert tool_error["output"] == "Host fixture unavailable."
    assert permission_denied["type"] == "permission_denied"
    assert permission_denied["command"] == "fixture-only-tool"
    assert permission_denied["message"] == "Permission denied."
    assert claude_review["session_id"] in claude_review["session_log_path"]
    if failed_provider == "claude":
        assert claude_review["status"] == "failed"
        assert claude_review["return_code"] == 24
        assert claude_review["stdout"] == ""
        assert claude_review["partial_messages"] == [candidate, progress]
        assert {"type": "capture", "invalid_event_count": 1} in other_diagnostics
        assert any(diagnostic.get("output") == turn_error for diagnostic in other_diagnostics)
    else:
        assert claude_review["status"] == "succeeded"
        assert claude_review["return_code"] == 0
        assert claude_review["stdout"] == candidate + "\n" + coverage
        assert claude_review["partial_messages"] == []
        assert not other_diagnostics


@pytest.mark.parametrize(
    ("terminal_event", "phase", "expected_stdout"),
    [(None, None, ""), ("turn.completed", "commentary", ""), ("turn.completed", None, "review")],
)
def test_codex_zero_exit_requires_a_completed_review(terminal_event: Optional[str], phase: Optional[str], expected_stdout: str, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Require completion and handle message streams that omit the optional phase."""
    runner = load_loupe_runner()
    event_path = tmp_path / "events.jsonl"
    events = [codex_item("agent_message", text="review", **({"phase": phase} if phase else {}))]
    if terminal_event is not None:
        events.append({"type": terminal_event})
    write_reviewer_events(event_path, *events)
    reviewer = runner.Reviewer("fixture", "cat {}".format(shlex.quote(str(event_path))), "{review_scope}", output_parser=runner.capture_codex_review)

    exit_code = runner.main(["test scope"], reviewers=(reviewer,))

    result = json.loads(capsys.readouterr().out)["reviewers"][0]
    assert exit_code == (0 if expected_stdout else 1)
    assert result["status"] == ("succeeded" if expected_stdout else "failed")
    assert result["return_code"] == 0
    assert result["stdout"] == expected_stdout
    assert result["partial_messages"] == ([] if expected_stdout else ["review"])


def test_codex_timeout_retains_partial_messages_and_diagnostics(tmp_path: pathlib.Path) -> None:
    """Read available evidence from the capture file when the process times out."""
    runner = load_loupe_runner()
    event_path = tmp_path / "events.jsonl"
    write_reviewer_events(
        event_path,
        codex_item("agent_message", text="Usable partial finding."),
        {"type": "item.started", "item": {"type": "command_execution", "id": "pending", "command": "bash -n changed.sh"}},
        {"type": "item.started", "item": {"type": "command_execution", "id": "completed", "command": "check"}},
        codex_item("command_execution", id="completed", command="check", status="declined", exit_code=None, aggregated_output="a" * 2048 + "b" * 2048),
        codex_item("error", message="Recoverable command error"),
        {"type": "error", "message": "Connection reset"},
    )
    reviewer = runner.Reviewer("fixture", "unused", "{review_scope}", output_parser=runner.capture_codex_review)
    run = runner.ReviewerRun(reviewer, "unused")
    run.timed_out = True
    with event_path.open("rb") as output:
        run.stdout_file = output
        result = run.result()

    assert result["status"] == "timed_out"
    assert result["partial_messages"] == ["Usable partial finding."]
    command, item_error, stream_error, capture, activity = result["diagnostics"]
    assert command["status"] == "declined"
    assert command["exit_code"] is None
    assert command["output"].startswith("a" * 1024 + "\n")
    assert command["output"].endswith("\n" + "b" * 1024)
    assert str(2048) in command["output"][1024:-1024]
    assert command["omitted_characters"] == {"output": 2048}
    assert command["output_truncated"]
    assert item_error == {"type": "item.error", "message": "Recoverable command error"}
    assert stream_error == {"type": "error", "message": "Connection reset"}
    assert capture == {"type": "capture", "missing": "turn.completed"}
    assert activity == {"type": "pending_command", "item_id": "pending", "command": "bash -n changed.sh"}


@pytest.mark.parametrize(
    ("terminal", "expected_diagnostic", "expected_messages"),
    [
        (None, {"type": "capture", "missing": "result"}, ["A candidate finding."]),
        ({"subtype": "success", "is_error": False, "result": " "}, {"type": "capture", "missing": "final_response"}, ["A candidate finding."]),
        ({"subtype": "success", "is_error": False, "num_turns": 0, "result": "A hook blocked the turn."}, {"type": "result", "reason": "zero_turns"}, ["A candidate finding."]),
        ({"subtype": "success", "is_error": True, "result": "A candidate finding."}, {"type": "result", "is_error": True}, ["A candidate finding."]),
        ({"subtype": "error_during_execution", "is_error": True, "result": "Another finding."}, {"type": "result", "is_error": True}, ["A candidate finding.", "Another finding."]),
        ({"subtype": "success", "is_error": False, "stop_reason": "max_tokens", "result": "Truncated."}, {"type": "result", "stop_reason": "max_tokens"}, ["A candidate finding.", "Truncated."]),
        ({"subtype": "success", "is_error": False, "stop_reason": "refusal", "result": "Refusal."}, {"type": "result", "stop_reason": "refusal"}, ["A candidate finding.", "Refusal."]),
        ({"subtype": "success", "is_error": False, "stop_reason": "pause_turn", "result": "Paused."}, {"type": "result", "stop_reason": "pause_turn"}, ["A candidate finding.", "Paused."]),
        (
            {"subtype": "success", "is_error": False, "stop_reason": "model_context_window_exceeded", "result": "Context limit."},
            {"type": "result", "stop_reason": "model_context_window_exceeded"},
            ["A candidate finding.", "Context limit."],
        ),
        (
            {"subtype": "success", "is_error": False, "stop_reason": "tool_deferred", "result": "Pending tool.", "deferred_tool_use": {"name": "Bash"}},
            {"type": "result", "stop_reason": "tool_deferred"},
            ["A candidate finding.", "Pending tool."],
        ),
        (
            {"subtype": "success", "is_error": False, "terminal_reason": "tool_deferred", "result": "Deferred."},
            {"type": "result", "terminal_reason": "tool_deferred"},
            ["A candidate finding.", "Deferred."],
        ),
        (
            {"subtype": "success", "is_error": False, "terminal_reason": "aborted_streaming", "result": "Partial."},
            {"type": "result", "terminal_reason": "aborted_streaming"},
            ["A candidate finding.", "Partial."],
        ),
    ],
)
def test_claude_zero_exit_without_completed_review(
    terminal: Optional[Dict[str, Any]], expected_diagnostic: Dict[str, Any], expected_messages: List[str], tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Keep process success separate from a complete, usable Claude review."""
    runner = load_loupe_runner()
    event_path = tmp_path / "events.jsonl"
    events = [claude_message("assistant", {"type": "text", "text": "A candidate finding."})]
    if terminal is not None:
        events.append({"type": "result", **terminal})
    write_reviewer_events(event_path, *events)
    reviewer = runner.Reviewer("fixture", "cat {}".format(shlex.quote(str(event_path))), "{review_scope}", output_parser=runner.capture_claude_review)

    exit_code = runner.main(["test scope"], reviewers=(reviewer,))

    result = json.loads(capsys.readouterr().out)["reviewers"][0]
    assert exit_code == 1
    assert result["status"] == "failed"
    assert result["return_code"] == 0
    assert result["stdout"] == ""
    assert result["partial_messages"] == expected_messages
    assert any(expected_diagnostic.items() <= diagnostic.items() for diagnostic in result["diagnostics"])


def test_claude_timeout_retains_completed_text_and_denial(tmp_path: pathlib.Path) -> None:
    """Recover completed top-level review text and in-stream permission evidence."""
    runner = load_loupe_runner()
    event_path = tmp_path / "events.jsonl"
    write_reviewer_events(
        event_path,
        claude_message("assistant", {"type": "text", "text": "A candidate finding."}, {"type": "thinking", "thinking": "Internal context."}),
        claude_message("assistant", {"type": "text", "text": "Subagent text."}, parent_tool_use_id="subagent"),
        claude_message("assistant", {"type": "text", "text": "Aborted text."}, aborted=True),
        {"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Unfinished sentence"}}},
        claude_message("assistant", {"type": "tool_use", "name": "Bash", "id": "running", "input": {"command": "bash -n candidate.sh"}}),
        claude_message("assistant", {"type": "tool_use", "name": "Bash", "id": "done", "input": {"command": "bash -n done.sh"}}),
        claude_message("user", {"type": "tool_result", "tool_use_id": "done", "content": ""}),
        claude_message("assistant", {"type": "tool_use", "name": "Bash", "id": "denied", "input": {"command": "check denied"}}),
        {"type": "system", "subtype": "permission_denied", "tool_use_id": "denied", "tool_name": "Bash", "decision_reason": "Denied by policy."},
        claude_message("user", {"type": "tool_result", "tool_use_id": "denied", "is_error": True, "content": "Permission denied."}),
        {"type": "tool_progress", "tool_use_id": "running", "tool_name": "Bash", "elapsed_time_seconds": 30, "heartbeat": True},
        {"type": "tool_progress", "tool_use_id": "running", "tool_name": "Bash", "elapsed_time_seconds": 60, "heartbeat": True},
    )
    reviewer = runner.Reviewer("fixture", "unused", "{review_scope}", output_parser=runner.capture_claude_review)
    run = runner.ReviewerRun(reviewer, "unused")
    run.timed_out = True
    with event_path.open("rb") as output:
        run.stdout_file = output
        result = run.result()

    assert result["status"] == "timed_out"
    assert result["stdout"] == ""
    assert result["partial_messages"] == ["A candidate finding.", "Aborted text."]
    assert result["partial_message_annotations"] == [{"index": 1, "aborted": True, "origin": "review"}]
    assert {"type": "capture", "missing": "result"} in result["diagnostics"]
    denial, _, activity = result["diagnostics"]
    assert denial["type"] == "permission_denied"
    assert denial["decision_reason"] == "Denied by policy."
    assert denial["output"] == "Permission denied."
    assert denial["command"] == "check denied"
    assert activity == {"type": "pending_command", "tool_use_id": "running", "command": "bash -n candidate.sh", "elapsed_time_seconds": 60, "heartbeat": True, "origin": "review"}


@pytest.mark.parametrize("process_code", [0, 17])
def test_claude_background_result_cannot_replace_the_original_review(process_code: int, capsys: pytest.CaptureFixture[str], tmp_path: pathlib.Path) -> None:
    """Keep the original prompted result for both successful and failed processes."""
    runner = load_loupe_runner()
    events = tmp_path / "events.jsonl"
    success = {"type": "result", "subtype": "success", "num_turns": 2, "is_error": False}
    write_reviewer_events(
        events,
        {**success, "origin": {"kind": "task-notification"}, "result": "Background notification before the review"},
        {**success, "result": "Original review"},
        claude_message("assistant", {"type": "text", "text": "Background progress"}),
        {**success, "origin": {"kind": "task-notification"}, "num_turns": 0, "result": ""},
        {**success, "result": "Later untagged result"},
    )
    command = "cat {}; exit {}".format(shlex.quote(str(events)), process_code)
    reviewer = runner.Reviewer("Claude fixture", command, "{review_scope}", output_parser=runner.capture_claude_review)

    assert runner.main(["scope"], reviewers=(reviewer,)) == int(process_code != 0)
    review = json.loads(capsys.readouterr().out)["reviewers"][0]
    assert review["return_code"] == process_code
    assert review["stdout"] == ("" if process_code else "Original review")
    assert review["partial_messages"] == (["Original review"] if process_code else [])


def test_claude_tracks_turn_origins_in_partial_text_and_pending_activity(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Keep unattributed evidence and mark tools that started after the original result."""
    runner = load_loupe_runner()
    events = tmp_path / "events.jsonl"
    success = {"type": "result", "subtype": "success", "is_error": False, "num_turns": 1}
    write_reviewer_events(
        events,
        claude_message("assistant", {"type": "text", "text": "Unattributed candidate."}),
        claude_message("assistant", {"type": "text", "text": "Background candidate."}, user_message_uuid="background"),
        {**success, "origin": {"kind": "task-notification"}, "user_message_uuid": "background", "result": "Background result"},
        claude_message("user", {"type": "text", "text": "Review prompt"}, uuid="original", origin={"kind": "human"}),
        claude_message("assistant", {"type": "text", "text": "Interrupted original candidate."}, aborted=True),
        {**success, "result": "Original result", "user_message_uuid": "original"},
        claude_message("assistant", {"type": "tool_use", "name": "Bash", "id": "later", "input": {"command": "check follow-up"}}),
        {"type": "tool_progress", "tool_use_id": "later", "elapsed_time_seconds": 30, "heartbeat": True},
    )
    reviewer = runner.Reviewer("Claude fixture", "cat {}; exit 17".format(shlex.quote(str(events))), "{review_scope}", output_parser=runner.capture_claude_review)
    artifact = tmp_path / "reviewers.json"

    assert runner.main(["scope", "--output", str(artifact)], reviewers=(reviewer,)) == 1

    review = json.loads(capsys.readouterr().out)["reviewers"][0]
    assert review["partial_messages"] == ["Unattributed candidate.", "Interrupted original candidate.", "Original result"]
    assert review["partial_message_annotations"] == [{"index": 0, "aborted": False, "origin": "unknown"}, {"index": 1, "aborted": True, "origin": "review"}]
    activity = review["diagnostics"][-1]
    assert (activity["tool_use_id"], activity["origin"], activity["elapsed_time_seconds"]) == ("later", "follow_up", 30)
    command = [sys.executable, str(RESULT_READER_PATH), str(artifact)]
    summary = json.loads(subprocess.check_output([*command, "--max-bytes", "384"]))
    assert summary["reviewers"][0]["has_partial_message_annotations"]
    page = json.loads(subprocess.check_output([*command, "--reviewer", "1", "--field", "partial_message_annotations"]))
    assert json.loads(page["text"]) == review["partial_message_annotations"]


def test_claude_keeps_mixed_origin_terminal_text_as_unattributed_evidence(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A result tied to both review and background prompts cannot complete the review."""
    runner = load_loupe_runner()
    events = tmp_path / "events.jsonl"
    write_reviewer_events(
        events,
        claude_message("user", {"type": "text", "text": "Review prompt"}, uuid="original", origin={"kind": "human"}),
        claude_message("user", {"type": "text", "text": "Background trigger"}, uuid="background", origin={"kind": "auto-continuation"}),
        {"type": "result", "subtype": "success", "is_error": False, "user_message_uuids": ["original", "background"], "result": "Mixed candidate."},
    )
    reviewer = runner.Reviewer("Claude fixture", "cat {}".format(shlex.quote(str(events))), "{review_scope}", output_parser=runner.capture_claude_review)

    assert runner.main(["scope"], reviewers=(reviewer,)) == 1

    review = json.loads(capsys.readouterr().out)["reviewers"][0]
    assert review["status"] == "failed"
    assert review["stdout"] == ""
    assert review["partial_messages"] == ["Mixed candidate."]
    assert review["partial_message_annotations"] == [{"index": 0, "aborted": False, "origin": "unknown"}]


def test_diagnostics_budget_retains_terminal_error_and_active_command(capsys: pytest.CaptureFixture[str], tmp_path: pathlib.Path) -> None:
    """Bound diagnostic output during collection while retaining the cause and latest activity."""
    runner = load_loupe_runner()
    events = tmp_path / "events.jsonl"
    noisy_checks = [claude_message("user", {"type": "tool_result", "tool_use_id": str(index), "is_error": True, "content": "x" * 2500}) for index in range(100)]
    write_reviewer_events(
        events,
        claude_message("assistant", {"type": "text", "text": "An earlier finding."}),
        claude_message("assistant", {"type": "text", "text": "Session credentials expired."}, error="authentication_failed"),
        *noisy_checks,
        claude_message("assistant", {"type": "tool_use", "id": "check", "name": "Bash", "input": {"command": "bash " + "\N{GRINNING FACE}" * 6000}}),
        {"type": "tool_progress", "tool_use_id": "check", "tool_name": "Bash", "elapsed_time_seconds": 42, "heartbeat": True},
        {"type": "result", "subtype": "error_during_execution", "is_error": True, "api_error_status": 401, "terminal_reason": "api_error", "result": "Sign in again."},
    )
    reviewer = runner.Reviewer("Claude fixture", "cat {}".format(shlex.quote(str(events))), "{review_scope}", output_parser=runner.capture_claude_review)
    output = tmp_path / "reviewers.json"

    assert runner.main(["scope", "--output", str(output)], reviewers=(reviewer,)) == 1
    stdout = capsys.readouterr().out
    assert output.read_text(encoding="utf-8") == stdout
    review = json.loads(stdout)["reviewers"][0]
    assert review["partial_messages"] == ["An earlier finding."]
    diagnostics = review["diagnostics"]
    assert len(json.dumps(diagnostics, separators=(",", ":")).encode("ascii")) <= runner.DIAGNOSTICS_LIMIT_BYTES
    assert len(diagnostics) + review["diagnostics_omitted"] == len(noisy_checks) + 3
    assert next(event for event in diagnostics if event["type"] == "assistant_error")["output"] == "Session credentials expired."
    assert any(event.get("tool_use_id") == "99" for event in diagnostics)
    terminal = next(event for event in diagnostics if event["type"] == "result")
    assert terminal["api_error_status"] == 401
    assert terminal["output"] == "Sign in again."
    activity = diagnostics[-1]
    assert activity["tool_use_id"] == "check"
    assert activity["elapsed_time_seconds"] == 42
    assert activity["text_truncated"] is True


@pytest.mark.parametrize("merge", [False, True])
def test_diagnostics_reject_oversized_addition_without_evicting_retained_records(merge: bool) -> None:
    """Keep useful evidence when there is no room for an ordinary record or update."""
    runner = load_loupe_runner()
    diagnostics = runner.Diagnostics()
    for index in range(4):
        diagnostics.add({"type": "assistant_error", "message": "a" * 3500, "index": index}, important=True)
    diagnostics.add({"type": "tool_error", "command": "check host layout", "output": "b" * 500}, tool_id="blocked")
    diagnostics.add({"type": "command_execution", "command": "check migration"})
    previous_records = diagnostics.records()
    previous_size = diagnostics.size
    assert len(previous_records) == 6
    assert diagnostics.omitted == 0

    diagnostics.add({"type": "permission_denied", "message": "c" * 3000}, tool_id="blocked" if merge else "new")

    assert diagnostics.records() == previous_records
    assert diagnostics.size == previous_size
    assert diagnostics.omitted == 1

    if merge:
        diagnostics.add({"type": "permission_denied", "message": "Denied by policy."}, tool_id="blocked")
        records = diagnostics.records()
        assert records[:-1] == previous_records[:-2] + previous_records[-1:]
        assert records[-1]["type"] == "permission_denied"
        assert records[-1]["output"] == "b" * 500
        assert diagnostics.omitted == 1


def test_diagnostics_keep_recent_records_and_refill_with_older_records_that_fit() -> None:
    """Skip a large record and use its space for smaller evidence in priority order."""
    runner = load_loupe_runner()
    diagnostics = runner.Diagnostics()
    for index in range(4):
        diagnostics.add({"type": "assistant_error", "message": "a" * 3000, "index": index}, important=True)
    diagnostics.add({"type": "command_execution", "command": "older check", "output": "b" * 400})
    diagnostics.add({"type": "command_execution", "command": "c" * 2500})
    diagnostics.add({"type": "command_execution", "command": "recent check", "output": "d" * 650})
    assert diagnostics.omitted == 0

    diagnostics.add({"type": "turn.failed", "message": "e" * 2000}, important=True)
    assert [row["command"] for row in diagnostics.records() if "command" in row] == ["older check", "recent check"]
    assert diagnostics.omitted == 1

    diagnostics.add({"type": "command_execution", "command": "latest check", "output": "f" * 1440})
    records = diagnostics.records()
    assert [row["command"] for row in records if "command" in row] == ["older check", "latest check"]
    assert [row["index"] for row in records if row["type"] == "assistant_error"] == [0, 1, 2, 3]
    assert records[-2]["type"] == "turn.failed"
    assert diagnostics.omitted == 2
    assert len(json.dumps(records, separators=(",", ":")).encode("ascii")) <= runner.DIAGNOSTICS_LIMIT_BYTES


def test_diagnostic_omissions_account_for_further_clipping_and_merges() -> None:
    """Keep exact source excerpts and counts through Claude tool diagnostic updates."""
    runner = load_loupe_runner()
    diagnostics = runner.Diagnostics()
    output = "\N{GRINNING FACE}" * 2500 + "\N{ROCKET}" * 2500
    diagnostics.add({"type": "tool_error", "output": output}, tool_id="tool")
    first_omitted = diagnostics.records()[0]["omitted_characters"]["output"]
    assert first_omitted > len(output) - runner.COMMAND_OUTPUT_LIMIT

    diagnostics.add({"type": "permission_denied", "message": "a" * 1400}, tool_id="tool")

    (merged,) = diagnostics.records()
    assert merged["type"] == "permission_denied"
    assert merged["output_truncated"] is True
    assert merged["message"] == "a" * 1400
    omitted = merged["omitted_characters"]["output"]
    assert omitted > first_omitted
    retained_per_end = (len(output) - omitted) // 2
    assert retained_per_end > 0
    assert merged["output"].startswith(output[:retained_per_end] + "\n")
    assert merged["output"].endswith("\n" + output[-retained_per_end:])
    assert str(omitted) in merged["output"][retained_per_end:-retained_per_end]
    assert len(json.dumps(merged, separators=(",", ":")).encode("ascii")) + 1 <= runner.DIAGNOSTIC_LIMIT_BYTES

    command = "start " + "\N{ROCKET}" * 5000 + " end"
    diagnostics.add({"type": "tool_error", "output": "replacement", "command": command}, tool_id="tool")

    (merged,) = diagnostics.records()
    assert merged["type"] == "permission_denied"
    assert merged["output"] == "replacement"
    assert merged["output_truncated"] is False
    assert merged["text_truncated"] is True
    assert set(merged["omitted_characters"]) == {"command"}
    omitted = merged["omitted_characters"]["command"]
    retained_per_end = (len(command) - omitted) // 2
    assert merged["command"].startswith(command[:retained_per_end] + "\n")
    assert merged["command"].endswith("\n" + command[-retained_per_end:])
    assert str(omitted) in merged["command"][retained_per_end:-retained_per_end]


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_reviewer_waits_for_descendant_output_on_either_pipe(stream: str, capsys: pytest.CaptureFixture[str]) -> None:
    """Include late descendant output after the process that launched the reviewer exits."""
    runner = load_loupe_runner()
    child = "import sys, time; time.sleep(0.15); sys.{}.write('late output')".format(stream)
    other_stream = "stderr" if stream == "stdout" else "stdout"
    parent = "import subprocess, sys; subprocess.Popen([sys.executable, '-c', {!r}], {}=subprocess.DEVNULL)".format(child, other_stream)
    reviewer = runner.Reviewer("fixture", fixture_command(parent), "{review_scope}")
    assert runner.main(["test scope"], reviewers=(reviewer,)) == 0
    result = json.loads(capsys.readouterr().out)["reviewers"][0]
    assert result["status"] == "succeeded"
    assert result[stream] == "late output"


def observe_reviewer_exit(runner: ModuleType, run: Any) -> None:
    """Wait for the leader to exit while leaving its PID owned by the runner."""
    observer = runner.ReviewerExits()
    try:
        observer.register(run)
        deadline = time.monotonic() + 4
        while not run.process_exited and time.monotonic() < deadline:
            observer.poll((run,))
            time.sleep(0.01)
    finally:
        observer.close()
    assert run.process_exited
    assert run.process.returncode is None


@pytest.mark.parametrize(
    ("platform", "leader_exited", "processes", "group_exited"),
    [
        ("darwin", True, b"42 Z\n21 S\n", True),
        ("darwin", True, b"42 Z\n42 S\n21 S\n", False),
        ("darwin", True, b"21 S\n", True),
        ("darwin", True, None, False),
        ("darwin", True, b"", False),
        ("darwin", False, b"42 Z\n", False),
        ("linux", True, b"42 Z\n", False),
    ],
)
def test_group_permission_error_only_ignored_after_verified_macos_exit(platform: str, leader_exited: bool, processes: Optional[bytes], group_exited: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    """Treat Darwin's zombie-only group like an exited group while preserving real cleanup failures."""
    runner = load_loupe_runner()
    group_id = 42
    denied = PermissionError(errno.EPERM, "Signal denied")
    probes = []

    def deny_signal(pid: int, signal_number: int) -> None:
        assert pid == group_id
        assert signal_number == signal.SIGKILL
        raise denied

    def process_snapshot(*_args: Any, **_kwargs: Any) -> bytes:
        probes.append(True)
        if processes is None:
            raise subprocess.TimeoutExpired("ps", 1)
        return processes

    monkeypatch.setattr(runner, "sys", SimpleNamespace(platform=platform))
    monkeypatch.setattr(runner.os, "killpg", deny_signal)
    monkeypatch.setattr(runner.subprocess, "check_output", process_snapshot)
    run = SimpleNamespace(process=SimpleNamespace(pid=group_id, returncode=None), process_exited=leader_exited, ownership_lost=False, collection_error=None)

    assert runner.signal_reviewer_group(run, signal.SIGKILL) is False
    assert bool(probes) == (platform == "darwin" and leader_exited)
    assert run.collection_error == (None if group_exited else str(denied))


def test_kqueue_observer_handles_fast_exit_and_notification(monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise the fallback used on macOS Python versions without waitid."""
    runner = load_loupe_runner()
    queue_closed = False

    class ProcessQueue:
        def control(self, changes: Optional[Sequence[Any]], count: int, timeout: int) -> List[Any]:
            assert timeout == 0
            if changes is None:
                assert count == 2
                return [SimpleNamespace(ident=41)]
            (change,) = changes
            assert count == 0
            assert change.filter == -5
            assert change.fflags == 8
            if change.ident == 42:
                raise ProcessLookupError(errno.ESRCH, "fixture already exited")
            return []

        def close(self) -> None:
            nonlocal queue_closed
            queue_closed = True

    monkeypatch.delattr(runner.os, "waitid", raising=False)
    monkeypatch.setattr(runner.select, "kqueue", ProcessQueue, raising=False)
    monkeypatch.setattr(runner.select, "kevent", lambda pid, **fields: SimpleNamespace(ident=pid, **fields), raising=False)
    for symbol, value in (("KQ_FILTER_PROC", -5), ("KQ_EV_ADD", 1), ("KQ_EV_ONESHOT", 2), ("KQ_NOTE_EXIT", 8)):
        monkeypatch.setattr(runner.select, symbol, value, raising=False)
    slow = SimpleNamespace(process=SimpleNamespace(pid=41, returncode=None), process_exited=False)
    fast = SimpleNamespace(process=SimpleNamespace(pid=42, returncode=None), process_exited=False)

    observer = runner.ReviewerExits()
    try:
        observer.register(slow)
        observer.register(fast)
        assert fast.process_exited
        assert not slow.process_exited
        observer.poll((slow, fast))
        assert slow.process_exited
        assert slow.process.returncode is None
        assert fast.process.returncode is None
    finally:
        observer.close()
    assert queue_closed


@pytest.mark.parametrize("hold_stdout", [False, True])
def test_deadline_distinguishes_ready_eof_from_open_descendant_pipe(hold_stdout: bool) -> None:
    """Classify an already-exited leader based on whether capture can finish."""
    runner = load_loupe_runner()
    events = [codex_item("agent_message", phase="final_answer", text="A complete review."), {"type": "turn.completed"}]
    body = "import subprocess, sys; "
    if hold_stdout:
        body += "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(4)'], stderr=subprocess.DEVNULL); "
    body += "print({!r}, flush=True)".format("\n".join(json.dumps(event) for event in events))
    reviewer = runner.Reviewer("fixture", fixture_command(body), "{review_scope}", output_parser=runner.capture_codex_review)
    run = runner.ReviewerRun(reviewer, reviewer.build_command("scope"))
    run.launch()
    try:
        observe_reviewer_exit(runner, run)
        runner.wait_for_reviewer_runs((run,), 0)
        review = run.result()
        assert review["return_code"] == 0
        if hold_stdout:
            assert review["status"] == "timed_out"
            assert review["partial_messages"] == ["A complete review."]
            assert review["diagnostics"][-1] == {
                "type": "capture_timeout",
                "reason": "output_open_after_process_exit",
                "streams": ["stdout"],
                "provider_completed": True,
            }
        else:
            assert review["status"] == "succeeded"
            assert review["stdout"] == "A complete review."
    finally:
        if runner.signal_reviewer_group(run, signal.SIGKILL):
            run.process.wait(timeout=3)
        run.close()


@pytest.mark.parametrize("sibling_hangs", [False, True])
def test_finished_review_group_cleans_up_helper_with_closed_streams(sibling_hangs: bool, tmp_path: pathlib.Path) -> None:
    """Clean up a finished group's helper even when another reviewer times out."""
    runner = load_loupe_runner()
    ready = tmp_path / "ready"
    release = tmp_path / "release"
    survived = tmp_path / "survived"
    helper = """
import pathlib, signal, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
pathlib.Path({!r}).touch()
deadline = time.monotonic() + 5
while time.monotonic() < deadline:
    if pathlib.Path({!r}).exists():
        pathlib.Path({!r}).touch()
        break
    time.sleep(0.01)
""".format(str(ready), str(release), str(survived))
    start_helper = """
import pathlib, subprocess, sys, time
subprocess.Popen([sys.executable, '-c', {!r}], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
deadline = time.monotonic() + 4
while time.monotonic() < deadline and not pathlib.Path({!r}).exists():
    time.sleep(0.01)
assert pathlib.Path({!r}).exists()
print('complete')
""".format(helper, str(ready), str(ready))
    reviewers = (
        runner.Reviewer("finished", fixture_command(start_helper), "{review_scope}"),
        runner.Reviewer("sibling", "exec sleep 5" if sibling_hangs else "printf sibling", "{review_scope}"),
    )
    runs = [runner.ReviewerRun(reviewer, reviewer.build_command("scope")) for reviewer in reviewers]
    try:
        runs[0].launch()
        observe_reviewer_exit(runner, runs[0])
        runs[1].launch()
        runner.wait_for_reviewer_runs(runs, 0.5)
        assert ready.exists()
        assert runs[0].result()["status"] == "succeeded"
        assert runs[0].result()["stdout"] == "complete\n"
        assert runs[1].result()["status"] == ("timed_out" if sibling_hangs else "succeeded")
        release.touch()
        time.sleep(0.15)
        assert not survived.exists()
    finally:
        for run in runs:
            if runner.signal_reviewer_group(run, signal.SIGKILL):
                run.process.wait(timeout=3)
            run.close()


def test_selector_setup_failure_reaps_launched_reviewers(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Terminate a group when the wait fails before registering its pipes."""
    runner = load_loupe_runner()
    launched = []
    launch = runner.ReviewerRun.launch

    def record_launch(run: Any) -> None:
        launch(run)
        launched.append(run.process)

    def fail_selector() -> None:
        raise OSError("fixture selector setup failure")

    monkeypatch.setattr(runner.ReviewerRun, "launch", record_launch)
    monkeypatch.setattr(runner.selectors, "DefaultSelector", fail_selector)
    reviewer = runner.Reviewer("fixture", "exec sleep 5", "{review_scope}")

    assert runner.main(["scope"], reviewers=(reviewer,)) == 1

    (process,) = launched
    result = json.loads(capsys.readouterr().out)["reviewers"][0]
    assert result["status"] == "failed"
    assert result["return_code"] == process.returncode
    assert process.returncode in (-signal.SIGTERM, -signal.SIGKILL)
    assert "fixture selector setup failure" in result["stderr"]


@pytest.mark.parametrize("interrupt", [signal.SIGINT, signal.SIGTERM])
def test_batch_interruption_produces_results_and_reaps_reviewers(interrupt: signal.Signals, tmp_path: pathlib.Path) -> None:
    """Exercise the runner's installed interruption handlers in a separate process."""
    ready = tmp_path / "ready"
    provider = "import pathlib, time; print('partial', flush=True); pathlib.Path({!r}).touch(); time.sleep(8)".format(str(ready))
    driver = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location('fixture', sys.argv[1])
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
runner.PROCESS_TERMINATION_SECONDS = 0.05
reviewer = runner.Reviewer('fixture', sys.argv[2], '{review_scope}')
sys.exit(runner.main(['scope'], reviewers=(reviewer,)))
"""
    command = [sys.executable, "-c", driver, str(RUNNER_PATH), fixture_command(provider)]
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as parent:
        try:
            deadline = time.monotonic() + 4
            while not ready.exists() and time.monotonic() < deadline:
                time.sleep(0.01)
            assert ready.exists()
            os.kill(parent.pid, interrupt)
            stdout, stderr = parent.communicate(timeout=4)
            assert not stderr
            assert parent.returncode == 128 + interrupt
        finally:
            if parent.poll() is None:
                parent.terminate()
    review = json.loads(stdout)["reviewers"][0]
    assert review["status"] == "failed"
    assert review["return_code"] in (-signal.SIGTERM, -signal.SIGKILL)
    assert review["stdout"] == "partial\n"


def test_timeout_kills_surviving_group_after_leader_exits(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    """Use SIGKILL even when the leader exited and the surviving process closed its pipes."""
    runner = load_loupe_runner()
    ready = tmp_path / "ready"
    closed = tmp_path / "closed"
    leak = tmp_path / "survived"
    release = tmp_path / "release"
    child = """
import os
import pathlib
import signal
import time

def on_term(*args):
    os.close(1)
    os.close(2)
    pathlib.Path({!r}).touch()

signal.signal(signal.SIGTERM, on_term)
pathlib.Path({!r}).touch()
deadline = time.monotonic() + 5.0
while time.monotonic() < deadline:
    if pathlib.Path({!r}).exists():
        pathlib.Path({!r}).touch()
        break
    time.sleep(0.01)
""".format(str(closed), str(ready), str(release), str(leak))
    parent = "import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {!r}]); print('partial output', flush=True); time.sleep(6)".format(child)
    reviewer = runner.Reviewer("fixture", fixture_command(parent), "{review_scope}")
    run = runner.ReviewerRun(reviewer, reviewer.build_command("scope"))
    sibling = runner.Reviewer("sibling", "printf ok", "{review_scope}")
    sibling_run = runner.ReviewerRun(sibling, sibling.build_command("scope"))
    monkeypatch.setattr(runner, "PROCESS_TERMINATION_SECONDS", 0.3)
    run.launch()
    try:
        deadline = time.monotonic() + 3
        while not ready.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert ready.exists()
        sibling_run.launch()
        runner.wait_for_reviewer_runs((run, sibling_run), 0.5)
        assert closed.exists()
        result = run.result()
        assert result["status"] == "timed_out"
        assert result["return_code"] != 0
        assert result["stdout"] == "partial output\n"
        assert sibling_run.result()["status"] == "succeeded"
    finally:
        release.touch()
        run.close()
        sibling_run.close()
    time.sleep(0.15)
    assert not leak.exists()


@pytest.mark.parametrize(
    ("command", "arguments", "expected_status"),
    [
        ("printf ok # {session_id}", ["persistent success"], "succeeded"),
        ("exit 4 # {session_id}", ["persistent failure"], "failed"),
        ("sleep 10 # {session_id}", ["--timeout-seconds", "0", "persistent timeout"], "timed_out"),
    ],
)
def test_persistent_session_metadata_survives_reviewer_outcomes(
    command: str,
    arguments: List[str],
    expected_status: str,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Retain assigned session metadata across successful, failed, and timed-out runs."""
    runner = load_loupe_runner()
    session_id = "aaaaaaaa-bbbb-4ccc-8ddd-111111111111"
    reviewer = runner.Reviewer("Persistent", command, "{review_scope}", session_log_path=runner.claude_session_log_path)
    monkeypatch.setattr(runner.uuid, "uuid4", lambda: session_id)

    runner.main(arguments, reviewers=(reviewer,), environment={"CLAUDE_CONFIG_DIR": "/config"})

    payload = json.loads(capsys.readouterr().out)
    result = payload["reviewers"][0]
    assert result["status"] == expected_status
    assert result["session_id"] == session_id
    assert result["session_log_path"] == "/config/projects/{}/{}.jsonl".format(runner.re.sub(r"[^A-Za-z0-9]", "-", payload["git_root"]), session_id)


def test_zero_timeout_immediately_stops_active_reviewer(capsys: pytest.CaptureFixture[str]) -> None:
    """Treat a zero timeout as an immediate global reviewer timeout."""
    runner = load_loupe_runner()
    reviewers = (runner.Reviewer("slow", "sleep 10", "{review_scope}"),)

    exit_code = runner.main(["--timeout-seconds", "0", "immediate timeout"], reviewers=reviewers)

    assert exit_code == 1
    result = json.loads(capsys.readouterr().out)["reviewers"][0]
    assert result["status"] == "timed_out"
    assert result["timed_out"] is True


def test_json_output_rejects_nonfinite_numbers(capsys: pytest.CaptureFixture[str]) -> None:
    """Keep emitted reviewer artifacts valid for strict JSON parsers."""
    runner = load_loupe_runner()

    with pytest.raises(ValueError, match="Out of range"):
        runner.emit_json_output({"invalid": float("nan")}, None)

    assert capsys.readouterr().out == ""


def test_review_output_file_matches_stdout(capsys: pytest.CaptureFixture[str], tmp_path: pathlib.Path) -> None:
    """Write the exact emitted reviewer JSON to the requested output file."""
    runner = load_loupe_runner()
    output_path = tmp_path / "reviewers.json"
    reviewers = (runner.Reviewer("only", "printf result", "{review_scope}"),)

    exit_code = runner.main(["--output", str(output_path), "artifact scope"], reviewers=reviewers)

    stdout = capsys.readouterr().out
    assert exit_code == 0
    assert output_path.read_text(encoding="utf-8") == stdout
    payload = json.loads(stdout)
    assert payload["review_scope"] == "artifact scope"
    assert payload["reviewers"][0]["stdout"] == "result"


@pytest.mark.parametrize("has_reviewer", [False, True])
def test_artifact_only_does_not_change_success_or_empty_batch_exit(has_reviewer: bool, capsys: pytest.CaptureFixture[str], tmp_path: pathlib.Path) -> None:
    """Save the normal result shape and preserve stderr and exit status."""
    runner = load_loupe_runner()
    output_path = tmp_path / "reviewers.json"
    reviewers = (runner.Reviewer("only", "printf result", "{review_scope}"),) if has_reviewer else ()

    exit_code = runner.main(["--artifact-only", "--output", str(output_path), "artifact scope"], reviewers=reviewers)

    captured = capsys.readouterr()
    assert exit_code == int(not has_reviewer)
    assert not captured.out
    assert bool(captured.err) == (not has_reviewer)
    results = json.loads(output_path.read_text(encoding="utf-8"))["reviewers"]
    assert [row["stdout"] for row in results] == (["result"] if has_reviewer else [])


@pytest.mark.parametrize("fallback_fails", [False, True])
def test_artifact_only_preserves_batch_after_primary_write_fails(fallback_fails: bool, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    """Recover all reviewers from a private file or emergency stdout after a write error."""
    runner = load_loupe_runner()
    monkeypatch.setattr(runner.tempfile, "tempdir", str(tmp_path))
    output = tmp_path / "absent" / "reviewers.json"
    reviewers = (
        runner.Reviewer("complete", "printf result", "{review_scope}"),
        runner.Reviewer("incomplete", "printf partial; exit 17", "{review_scope}"),
    )
    if fallback_fails:
        write_text = pathlib.Path.write_text

        def fail_fallback(path: pathlib.Path, text: str, **kwargs: Any) -> int:
            if not path.parent.name.startswith("loupe-recovery."):
                return write_text(path, text, **kwargs)
            raise OSError("fixture fallback write failure")

        monkeypatch.setattr(pathlib.Path, "write_text", fail_fallback)

    assert runner.main(["--artifact-only", "--output", str(output), "scope"], reviewers=reviewers) == 1

    captured = capsys.readouterr()
    assert str(output) in captured.err
    assert not output.exists()
    payload = json.loads(captured.out)
    if fallback_fails:
        assert "fixture fallback write failure" in captured.err
    else:
        path = pathlib.Path(payload["reviewers_artifact_fallback"])
        assert path.parent.parent == tmp_path
        assert path.parent.stat().st_mode & 0o777 == 0o700
        payload = json.loads(path.read_text(encoding="utf-8"))
        summary = json.loads(subprocess.check_output([sys.executable, str(RESULT_READER_PATH), str(path)]))
        assert [row["status"] for row in summary["reviewers"]] == ["succeeded", "failed"]
    assert [(row["return_code"], row["stdout"]) for row in payload["reviewers"]] == [(0, "result"), (17, "partial")]


@pytest.mark.skipif(sys.platform != "linux", reason="RLIMIT_AS behavior is platform-specific")
def test_noisy_reviewer_stderr_keeps_sibling_under_address_space_limit(tmp_path: pathlib.Path) -> None:
    """Bound serialized stderr without loading the complete captured stream into memory."""
    artifact = tmp_path / "reviewers.json"
    driver = """
import importlib.util, resource, sys
spec = importlib.util.spec_from_file_location('fixture', sys.argv[1])
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
runner.PROCESS_TERMINATION_SECONDS = 0.05
resource.setrlimit(resource.RLIMIT_AS, (128 * 1024**2, 128 * 1024**2))
noisy = runner.Reviewer('noisy', sys.argv[3], '{review_scope}')
sibling = runner.Reviewer('sibling', 'printf completed', '{review_scope}')
sys.exit(runner.main(['scope', '--artifact-only', '--output', sys.argv[2]], reviewers=(noisy, sibling)))
"""
    source = "import sys; out=sys.stderr.buffer; out.write(b'head'); [out.write(b'x'*1024**2) for _ in range(40)]; out.write(b'tail')"
    subprocess.run(
        [sys.executable, "-c", driver, str(RUNNER_PATH), str(artifact), fixture_command(source)],
        env=dict(os.environ, TMPDIR=str(tmp_path)),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=15,
    )

    noisy, sibling = json.loads(artifact.read_text(encoding="utf-8"))["reviewers"]
    expected_omitted = 40 * 1024**2 + len(b"headtail") - 64 * 1024
    assert noisy["stderr_omitted_bytes"] == expected_omitted
    assert noisy["stderr"].startswith("head")
    assert noisy["stderr"].endswith("tail")
    assert str(expected_omitted) in noisy["stderr"]
    assert len(noisy["stderr"].encode("utf-8")) < 65 * 1024
    assert sibling["stdout"] == "completed"
    assert sibling["status"] == "succeeded"


def test_artifact_reader_pages_large_findings_and_incomplete_sibling(capsys: pytest.CaptureFixture[str], tmp_path: pathlib.Path) -> None:
    """Recover all captured evidence from a normal mixed batch without printing its JSON."""
    runner = load_loupe_runner()
    output_path = tmp_path / "reviewers.json"
    completed_events = tmp_path / "completed.jsonl"
    incomplete_events = tmp_path / "incomplete.jsonl"
    escaped_text = 'line with "quotes", a \\ and a \t\x00\N{ROCKET}\n'
    final = escaped_text * 1200 + "A final finding near the end."
    candidate = "A retained partial finding.\n" + escaped_text * 200
    progress = "Later progress only."
    write_reviewer_events(completed_events, codex_item("agent_message", phase="commentary", text=progress), codex_item("agent_message", phase="final_answer", text=final), {"type": "turn.completed"})
    write_reviewer_events(
        incomplete_events,
        codex_item("agent_message", text=candidate),
        codex_item("agent_message", text=progress),
        {"type": "turn.failed", "error": {"message": "Stream error"}},
    )
    reviewers = (
        runner.Reviewer("Incomplete", "cat {}; printf 'stderr evidence' >&2; exit 17".format(shlex.quote(str(incomplete_events))), "{review_scope}", output_parser=runner.capture_codex_review),
        runner.Reviewer("Completed", "cat {}".format(shlex.quote(str(completed_events))), "{review_scope}", output_parser=runner.capture_codex_review),
    )

    assert runner.main(["--artifact-only", "--output", str(output_path), "scope"], reviewers=reviewers) == 1
    assert not capsys.readouterr().out

    def read(*options: str, limit: int = 4096) -> Dict[str, Any]:
        command = [sys.executable, str(RESULT_READER_PATH), str(output_path), *options]
        output = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout
        assert len(output) <= limit
        return json.loads(output)

    summary = read()["reviewers"]
    assert [(row["reviewer"], row["status"], row["return_code"]) for row in summary] == [(1, "failed", 17), (2, "succeeded", 0)]
    assert summary[0]["partial_message_count"] == 2
    assert summary[0]["diagnostic_count"] == 1
    assert summary[0]["has_stderr"] is True
    assert summary[1]["partial_message_count"] == 0
    assert summary[1]["has_stdout"] is True

    def recover(reviewer: str, field: str, first_page_limit: int = 4096) -> str:
        options = ["--reviewer", reviewer, "--field", field]
        page = read(*options)
        if first_page_limit < 4096:
            assert page["next_offset"] is not None
            offset = page["next_offset"]
            normal_page = read(*options, "--offset", str(offset))
            short_page = read(*options, "--offset", str(offset), "--max-bytes", str(first_page_limit), limit=first_page_limit)
            assert short_page["offset"] == normal_page["offset"] == offset
            assert 0 < len(short_page["text"]) < len(normal_page["text"])
            assert normal_page["text"].startswith(short_page["text"])
            page["text"] += short_page["text"]
            page["next_offset"] = short_page["next_offset"]
        pieces = [page["text"]]
        while page["next_offset"] is not None:
            offset = page["next_offset"]
            page = read(*options, "--offset", str(offset))
            assert page["offset"] == offset
            assert page["next_offset"] is None or page["next_offset"] == offset + len(page["text"]) > offset
            pieces.append(page["text"])
        return "".join(pieces)

    assert recover("2", "stdout", first_page_limit=256) == final
    assert json.loads(recover("1", "partial_messages")) == [candidate, progress]
    assert json.loads(recover("1", "diagnostics")) == [{"type": "turn.failed", "message": "Stream error"}]
    assert recover("1", "stderr") == "stderr evidence"


@pytest.mark.parametrize("limit", [384, 512])
def test_artifact_reader_pages_summary_with_stable_indices(limit: int, tmp_path: pathlib.Path) -> None:
    """Page complete rows and allow a smaller retry from the same cursor."""
    path = tmp_path / "reviewers.json"
    names = ("Claude Code Review", "Codex Review", "Codex Correctness", "Codex Design")
    path.write_text(json.dumps({"reviewers": [{"reviewer_name": name, "status": "succeeded", "return_code": 0, "elapsed_seconds": 1.234, "stdout": "finding"} for name in names]}), encoding="utf-8")
    command = [sys.executable, str(RESULT_READER_PATH), str(path)]
    full = json.loads(subprocess.check_output(command))
    assert "next_offset" not in full
    assert len(full["reviewers"]) == 4
    offset = 0
    rows = []
    for _ in names:
        options = ["--offset", str(offset)]
        output = subprocess.check_output([*command, *options, "--max-bytes", str(limit)])
        assert len(output) <= limit
        page = json.loads(output)
        assert page["reviewers"]
        rows.extend(page["reviewers"])
        if offset == 1:
            full_remainder = json.loads(subprocess.check_output([*command, *options]))
            assert page["reviewers"] == full_remainder["reviewers"][: len(page["reviewers"])]
        if page["next_offset"] is None:
            break
        assert page["next_offset"] == offset + len(page["reviewers"])
        offset = page["next_offset"]
    assert page["next_offset"] is None
    assert rows == full["reviewers"]
    assert [row["reviewer"] for row in rows] == [1, 2, 3, 4]


def test_artifact_reader_summary_page_handles_empty_batch(tmp_path: pathlib.Path) -> None:
    """Finish paging immediately when no reviewer was eligible."""
    path = tmp_path / "reviewers.json"
    path.write_text('{"reviewers":[]}', encoding="utf-8")

    output = subprocess.check_output([sys.executable, str(RESULT_READER_PATH), str(path), "--max-bytes", "384"])

    assert json.loads(output) == {"reviewers": [], "next_offset": None}


def test_artifact_reader_summary_page_cannot_split_oversized_row(tmp_path: pathlib.Path) -> None:
    """Return the earlier page while reporting a budget failure at the oversized row."""
    path = tmp_path / "reviewers.json"
    summary_fields = {"status": "succeeded", "return_code": 0, "elapsed_seconds": 0}
    path.write_text(json.dumps({"reviewers": [{**summary_fields, "reviewer_name": "first"}, {**summary_fields, "reviewer_name": "x" * 600}]}), encoding="utf-8")
    command = [sys.executable, str(RESULT_READER_PATH), str(path)]
    first = json.loads(subprocess.check_output([*command, "--max-bytes", "512"]))
    assert first["next_offset"] == 1
    options = ["--offset", str(first["next_offset"])]

    result = subprocess.run([*command, *options, "--max-bytes", "512"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)

    assert result.returncode == 1
    assert not result.stdout
    assert result.stderr
    retry = json.loads(subprocess.check_output([*command, *options, "--max-bytes", "1024"]))
    assert [row["reviewer"] for row in retry["reviewers"]] == [2]
    assert retry["next_offset"] is None


@pytest.mark.parametrize("artifact", [None, "{", "[]", '{"reviewers":[null]}'])
def test_artifact_reader_rejects_unreadable_results(artifact: Optional[str], tmp_path: pathlib.Path) -> None:
    """Report artifact failures without printing a misleading summary."""
    path = tmp_path / "reviewers.json"
    if artifact is not None:
        path.write_text(artifact, encoding="utf-8")

    result = subprocess.run([sys.executable, str(RESULT_READER_PATH), str(path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)

    assert result.returncode == 1
    assert not result.stdout
    assert result.stderr


def test_reviewer_elapsed_timer_starts_at_launch(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start reviewer elapsed timing at process launch instead of run construction."""
    runner = load_loupe_runner()
    run = runner.ReviewerRun(runner.Reviewer("timed", "printf ok", "{review_scope}"), "printf ok")
    times = iter((100.0, 100.25))

    class FakePopen:
        returncode = 0
        stdout = io.BytesIO()
        stderr = io.BytesIO()

        def poll(self) -> int:
            return 0

    monkeypatch.setattr(runner.time, "monotonic", lambda: next(times))
    monkeypatch.setattr(runner.subprocess, "Popen", lambda *_args, **_kwargs: FakePopen())

    assert run.started_at is None
    assert run.elapsed_seconds() == 0.0

    run.launch()
    assert run.is_running()
    run.close()
    assert not run.is_running()

    assert run.started_at == 100.0
    assert run.elapsed_seconds() == 0.25


def test_copied_package_forwards_exact_scope(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Pass the full explicit scope unchanged from arguments to a local reviewer."""
    package = tmp_path / "la-review"
    shutil.copytree(RUNNER_PATH.parents[3], package)
    runner = load_loupe_runner(package / RUNNER_PATH.relative_to(RUNNER_PATH.parents[3]))
    scope = "HEAD~2..HEAD  with spaces and 'quotes'"
    reviewer = runner.Reviewer("scope", "printf '%s' {prompt}", "{review_scope}")

    assert runner.main([scope], reviewers=(reviewer,), environment={}) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["review_scope"] == scope
    assert result["reviewers"][0]["stdout"] == scope
