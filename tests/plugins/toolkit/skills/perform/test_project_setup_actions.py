"""Bundled project-setup action and guidance mirror tests."""

import importlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[5]
SKILL_ROOT = REPOSITORY_ROOT / "plugins" / "toolkit" / "skills" / "perform"
BUNDLED_ACTIONS = SKILL_ROOT / "assets" / "toolkit_perform_actions"
SETUP_REFERENCES = SKILL_ROOT / "references" / "repository_setup"
SETUP_RESOURCES = (
    "docs/guides/repository_setup/new_repo_recipe.md",
    "docs/plugins/installation.md",
    "docs/guides/recommended_setup.md",
    "docs/guides/git_setup.md",
    "docs/guides/templates/codex_user_instructions.md",
    "docs/guides/computer_workspace/computer_workspace_recipe.md",
    "docs/guides/computer_workspace/computer_workspace_overview.md",
    "docs/guides/computer_workspace/templates/README.md",
    "docs/guides/computer_workspace/templates/instructions.md",
    "docs/guides/computer_workspace/templates/navigation.md",
    "docs/guides/computer_workspace/templates/paths.md",
    "docs/guides/computer_workspace/templates/checks.md",
    "docs/guides/computer_workspace/templates/codex.md",
    "docs/guides/computer_workspace/templates/system.md",
    "docs/guides/computer_workspace/templates/software.md",
    "docs/guides/computer_workspace/templates/automation.md",
    "docs/guides/computer_workspace/templates/automation/codex-login/README.md",
    "docs/guides/computer_workspace/templates/automation/codex-login/codex-daemon.desktop.in",
    "docs/guides/computer_workspace/templates/automation/codex-login/codex-daemon.plist.in",
    "docs/guides/computer_workspace/templates/backup_recovery.md",
    "docs/guides/computer_workspace/templates/history.md",
    "docs/guides/computer_workspace/templates/tasks.md",
    "docs/guides/computer_workspace/templates/artifacts.md",
    "docs/guides/computer_workspace/templates/installation.md",
    "docs/guides/computer_workspace/templates/maintenance.md",
    "docs/guides/computer_workspace/templates/configuration.md",
    "docs/guides/computer_workspace/templates/config/agents.json",
    "docs/guides/computer_workspace/templates/config/software-updates.json",
    "docs/guides/computer_workspace/templates/tasks/software/software-updates.json",
    "docs/guides/computer_workspace/templates/automation/scripts/software-updates/status.py",
    "docs/guides/computer_workspace/templates/automation/scripts/software-updates/README.md",
    "docs/guides/computer_workspace/templates/automation/scripts/spring-clean/status.py",
    "docs/guides/computer_workspace/templates/automation/scripts/spring-clean/README.md",
    "docs/guides/computer_workspace/templates/automation/scripts/verify-deployment/test_verify_deployment.py",
    "docs/guides/computer_workspace/templates/automation/scripts/verify-deployment/verify-deployment.py",
    "docs/guides/computer_workspace/computer_workspace_maintainer.md",
    "docs/guides/codex_notifications.md",
    "docs/guides/repository_setup/project_setup_agnostic.md",
    "docs/guides/repository_setup/project_setup_python.md",
    "docs/guides/repository_setup/pycharm_setup.md",
    "docs/guides/repository_setup/release_python_github.md",
)


@pytest.mark.parametrize("relative_path", SETUP_RESOURCES)
def test_project_setup_guidance_mirrors_are_current(relative_path):
    """Keep bundled setup and audit references byte-identical to their sources."""
    assert (SETUP_REFERENCES / relative_path).read_bytes() == (REPOSITORY_ROOT / relative_path).read_bytes()


def test_project_setup_payload_preserves_the_selected_source_tree():
    """Ship exactly the selected files and their source-relative directories."""
    expected_files = {pathlib.Path(path) for path in SETUP_RESOURCES}
    expected_directories = {parent for path in expected_files for parent in path.parents} - {pathlib.Path()}
    files = set()
    directories = set()
    for path in SETUP_REFERENCES.rglob("*"):
        relative = path.relative_to(SETUP_REFERENCES)
        if "__pycache__" in relative.parts or path.suffix == ".pyc":
            continue
        assert not path.is_symlink()
        if path.is_dir():
            directories.add(relative)
        else:
            assert path.is_file()
            files.add(relative)
    assert files == expected_files
    assert directories == expected_directories


@pytest.mark.parametrize("action_name", ["setup-new-repo", "setup-computer-workspace"])
def test_repository_setup_actions_are_interactive_and_plan_only(load_catalog, action_name):
    """Expose recipe-led setup intake without allowing edits during planning."""
    catalog = load_catalog(BUNDLED_ACTIONS)
    inspection = catalog.inspect(action_name + "[agnostic]")
    fields = inspection.action.fields

    assert catalog.diagnostics == []
    assert inspection.to_dict()["mode"] == "plan"
    assert fields["model"] == "default"
    assert fields["reasoning_effort"] == "high"
    assert fields["plan_reasoning_effort"] == "high"
    assert fields["plan_mode"] is True
    assert fields["goal_mode"] is False
    assert fields["no_edits"] is True
    assert fields["requires_interactive"] is True
    assert fields["prompt_vars"] == {}
    assert fields["custom_codex_args"] == []


@pytest.mark.parametrize(
    ("action_name", "variants", "mode"),
    [
        ("setup-new-repo", ("agnostic",), "plan"),
        ("setup-computer-workspace", ("agnostic",), "plan"),
        ("audit-project-setup", ("agnostic", "python"), "default"),
    ],
)
@pytest.mark.parametrize("existing_workspace", [False, True])
def test_copied_plugin_resolves_setup_and_audit_actions_without_changing_target(tmp_path, action_name, variants, mode, existing_workspace):
    """Resolve setup and audit selectors from the isolated plugin bundle."""
    plugin = tmp_path / "installed toolkit"
    shutil.copytree(SKILL_ROOT.parents[1], plugin, ignore=shutil.ignore_patterns("__pycache__"))
    skill = plugin / "skills" / "perform"
    target = tmp_path / "new repository"
    target.mkdir()
    if existing_workspace:
        (target / "README.md").write_text("Existing administration records\n", encoding="utf-8")
        (target / "system").mkdir()
        (target / "system" / "overview.md").write_text("Confirmed host facts\n", encoding="utf-8")
    original = {path.relative_to(target): path.read_bytes() if path.is_file() else None for path in target.rglob("*")}
    codex_home = tmp_path / "codex-home"
    codex_home.mkdir()
    environment = {key: value for key, value in os.environ.items() if key not in ("PYTHONPATH", "PYTHONHOME", "CODEX_HOME")}
    environment["CODEX_HOME"] = str(codex_home)

    selectors = [action_name + "[" + variant + "]" for variant in variants]
    invocations = [("list_perform_actions.py", ["--name=" + action_name])]
    invocations.extend(("get_perform_action.py", ["--inspect=" + selector]) for selector in selectors)
    for script, arguments in invocations:
        completed = subprocess.run(
            [sys.executable, str(skill / "scripts" / script), *arguments], cwd=str(target), env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, check=False
        )
        assert completed.returncode == 0, completed.stderr
        assert completed.stderr == ""
        response = json.loads(completed.stdout)
        assert not response.get("diagnostics")
        if script == "list_perform_actions.py":
            assert [variant["selector"] for variant in response["variants"]] == selectors
        else:
            assert response["mode"] == mode
            assert "prompt_vars" not in response

    for relative_path in SETUP_RESOURCES:
        assert (skill / "references" / "repository_setup" / relative_path).read_bytes() == (SETUP_REFERENCES / relative_path).read_bytes()
    assert {path.relative_to(target): path.read_bytes() if path.is_file() else None for path in target.rglob("*")} == original


def test_python_setup_uses_case_insensitive_pydocformatter_hook_filters():
    """Keep built-in and custom pydocformatter extension filters case-insensitive."""
    guidance = (REPOSITORY_ROOT / "docs/guides/repository_setup/project_setup_python.md").read_text(encoding="utf-8")

    assert guidance.count(r"files: (?i)\.(?:py|pyi|pyw|md)$") == 2
    assert r"files: (?i)\.(?:py|pyi|pyw|md|rpy|mdx)$" in guidance
    assert r"files: \.(?:py|pyi|pyw|md" not in guidance


def test_project_setup_audit_variants_are_bundled_and_nonmutating(load_catalog):
    """Expose both high-effort setup audits without edit permission."""
    catalog = load_catalog(BUNDLED_ACTIONS)

    assert catalog.diagnostics == []
    for selector in ("audit-project-setup[agnostic]", "audit-project-setup[python]"):
        fields = catalog.inspect(selector).action.fields
        assert fields["reasoning_effort"] == "high"
        assert fields["plan_reasoning_effort"] == "high"
        assert fields["no_edits"] is True
        assert fields["requires_interactive"] is False
        assert fields["prompt_vars"] == {}


def test_publish_release_remains_an_interactive_editing_action(load_catalog):
    """Keep release execution interactive and capable of following its runbook."""
    catalog = load_catalog(BUNDLED_ACTIONS)
    fields = catalog.inspect("publish-release[agnostic]").action.fields

    assert fields["reasoning_effort"] == "high"
    assert fields["no_edits"] is False
    assert fields["requires_interactive"] is True


def test_workspace_maintenance_template_is_a_valid_plan_action(load_catalog, tmp_path):
    """Validate the reusable action payload through the real catalog loader."""
    template = REPOSITORY_ROOT / "docs/guides/computer_workspace/templates/maintenance.md"
    blocks = re.findall(r"```json\n(.*?)\n```", template.read_text(encoding="utf-8"), re.DOTALL)
    assert len(blocks) == 1
    definition = json.loads(blocks[0])
    (tmp_path / "actions.json").write_text(json.dumps(definition), encoding="utf-8")
    catalog = load_catalog(tmp_path)
    inspection = catalog.inspect("spring-clean[agnostic]")
    assert catalog.diagnostics == []
    assert inspection.to_dict()["mode"] == "plan"
    fields = inspection.action.fields
    assert fields["model"] == "default"
    assert fields["reasoning_effort"] == fields["plan_reasoning_effort"] == "xhigh"
    assert fields["no_edits"] is True
    assert fields["plan_mode"] is True
    assert fields["goal_mode"] is False
    assert fields["requires_interactive"] is True
    assert fields["notes"] == ""


def test_general_catalog_only_bundles_the_loupe_followup(load_catalog):
    """Keep administration closeout and host checks out of unrelated repositories."""
    catalog = load_catalog(BUNDLED_ACTIONS)
    fields = catalog.inspect("loupe-fixes[agnostic]").action.fields

    assert catalog.diagnostics == []
    assert fields["plan_mode"] is True
    assert fields["no_edits"] is True
    assert fields["requires_interactive"] is True
    assert fields["reasoning_effort"] == fields["plan_reasoning_effort"] == "high"
    assert fields["model"] == "default"
    assert fields["notes"] == ""
    for name in ("list-tasks", "reboot-checks", "wrap-up"):
        assert catalog.list_actions(name=name) == []


@pytest.mark.parametrize(
    ("name", "mode", "no_edits", "interactive"),
    [
        ("list-tasks", "default", True, False),
        ("reboot-checks", "default", False, True),
        ("spring-clean", "plan", True, True),
        ("wrap-up", "default", False, True),
    ],
)
def test_generated_workspace_action_modes(load_catalog, tmp_path, name, mode, no_edits, interactive):
    """Honor each local workflow's execution and interaction contract."""
    template = REPOSITORY_ROOT / "docs/guides/computer_workspace/templates/maintenance.md"
    blocks = re.findall(r"```json\n(.*?)\n```", template.read_text(encoding="utf-8"), re.DOTALL)
    assert len(blocks) == 1
    local = tmp_path / "workspace-actions"
    local.mkdir()
    definition = json.loads(blocks[0])
    (local / "actions.json").write_text(json.dumps(definition), encoding="utf-8")
    before = (local / "actions.json").read_bytes()
    catalog = load_catalog(BUNDLED_ACTIONS, local)
    inspection = catalog.inspect(name + "[agnostic]")
    fields = inspection.action.fields
    assert catalog.list_actions(name=name)

    assert catalog.diagnostics == []
    assert inspection.to_dict()["mode"] == mode
    assert fields["no_edits"] is no_edits
    assert fields["requires_interactive"] is interactive
    assert fields["reasoning_effort"] == fields["plan_reasoning_effort"] == ("xhigh" if name == "spring-clean" else "high")
    assert fields["model"] == "default"
    assert fields["goal_mode"] is False
    assert fields["prompt_vars"] == {}
    assert fields["custom_codex_args"] == []
    assert fields["notes"] == ""
    catalog.render(name + "[agnostic]", {})
    assert (local / "actions.json").read_bytes() == before
    assert "loupe-fixes" not in definition["actions"]


def test_workspace_actions_preserve_overrides_and_ignores(load_catalog, tmp_path, file_data, write_file):
    """Respect deliberate repository customization after adopting workspace defaults."""
    template = REPOSITORY_ROOT / "docs/guides/computer_workspace/templates/maintenance.md"
    block = re.findall(r"```json\n(.*?)\n```", template.read_text(encoding="utf-8"), re.DOTALL)[0]
    local = tmp_path / "workspace-actions"
    definition = json.loads(block)
    write_file(local, definition)
    task_override = dict(definition["actions"]["list-tasks"]["agnostic"])
    task_override["gloss"] = "Local task report"
    bundled = json.loads((BUNDLED_ACTIONS / "actions.json").read_text(encoding="utf-8"))
    loupe_override = dict(bundled["actions"]["loupe-fixes"]["agnostic"])
    loupe_override.update(reasoning_effort="medium", plan_reasoning_effort="medium")
    write_file(
        local,
        file_data(
            actions={
                "list-tasks": {"agnostic": task_override},
                "loupe-fixes": {"agnostic": loupe_override},
            },
            ignore_actions=["wrap-up"],
        ),
        filename="z-overrides.json",
    )
    catalog = load_catalog(BUNDLED_ACTIONS, local)

    assert catalog.diagnostics == []
    assert catalog.inspect("list-tasks[agnostic]").action.fields["gloss"] == "Local task report"
    assert catalog.inspect("list-tasks[agnostic]").action.fields["no_edits"] is True
    assert catalog.inspect("loupe-fixes[agnostic]").action.fields["reasoning_effort"] == "medium"
    assert catalog.inspect("loupe-fixes[agnostic]").to_dict()["mode"] == "plan"
    assert catalog.list_actions(name="wrap-up") == []


@pytest.mark.parametrize("generated_workspace", [False, True])
def test_repository_discovery_limits_administration_actions_to_generated_workspaces(tmp_path, generated_workspace):
    """Discover local administration definitions without exposing them globally."""
    catalog_module = importlib.import_module("toolkit_perform_runtime.catalog")
    repository = tmp_path / "repository"
    subprocess.run(["git", "init", "--quiet", str(repository)], check=True)
    configuration = repository / ".codex"
    configuration.mkdir()
    (configuration / "config.toml").write_text("# Isolated test workspace\n", encoding="utf-8")
    if generated_workspace:
        template = REPOSITORY_ROOT / "docs/guides/computer_workspace/templates/maintenance.md"
        block = re.findall(r"```json\n(.*?)\n```", template.read_text(encoding="utf-8"), re.DOTALL)[0]
        definitions = configuration / "toolkit_perform_actions"
        definitions.mkdir()
        (definitions / "actions.json").write_text(block, encoding="utf-8")
    codex_home = tmp_path / "codex-home"
    codex_home.mkdir()
    environment = dict(os.environ, CODEX_HOME=str(codex_home))
    before = {path.relative_to(repository): path.read_bytes() for path in repository.rglob("*") if path.is_file()}
    catalog = catalog_module.load_action_catalog(bundled_dir=str(BUNDLED_ACTIONS), cwd=str(repository), env=environment, system_actions_dir=str(tmp_path / "no-system-actions"))

    assert catalog.diagnostics == []
    assert catalog.list_actions(name="loupe-fixes")
    for name in ("list-tasks", "reboot-checks", "wrap-up"):
        assert bool(catalog.list_actions(name=name)) is generated_workspace
        if generated_workspace:
            catalog.inspect(name + "[agnostic]")
            catalog.render(name + "[agnostic]", {})
    assert {path.relative_to(repository): path.read_bytes() for path in repository.rglob("*") if path.is_file()} == before
