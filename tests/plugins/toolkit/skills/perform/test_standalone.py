"""High-level standalone launcher facade tests."""

import importlib
import json
import pathlib

import pytest

catalog_module = importlib.import_module("toolkit_perform_runtime.catalog")
diagnostics_module = importlib.import_module("toolkit_perform_runtime.diagnostics")
discovery_module = importlib.import_module("toolkit_perform_runtime.discovery")
standalone_module = importlib.import_module("toolkit_perform_runtime.standalone")
validation_module = importlib.import_module("toolkit_perform_runtime.validation")


def make_launcher(tmp_path, file_data, write_file, load_catalog, actions):
    """Create one facade backed by an explicit action source."""
    source = tmp_path / "source"
    write_file(source, file_data(actions=actions))
    return standalone_module.StandaloneLauncher(load_catalog(source))


def test_facade_lists_shows_and_prepares_actions(tmp_path, complete, file_data, write_file, load_catalog):
    launcher = make_launcher(
        tmp_path,
        file_data,
        write_file,
        load_catalog,
        {"test": {"agnostic": complete(prompt_vars={"Target": "Target"}, prompt="Inspect %Target%.", requires_interactive=False)}},
    )
    assert launcher.list_actions("test") == {
        "blocked_actions": [],
        "variants": [
            {
                "selector": "test[agnostic]",
                "name": "test",
                "language": "agnostic",
                "gloss": "Test action",
                "prompt_vars": {"Target": "Target"},
            }
        ],
    }
    shown = launcher.show_action("test")
    assert shown["selector"] == "test[agnostic]"
    assert shown["action"]["prompt"] == "Inspect %Target%."
    spec = launcher.prepare_launch("test", variable_bindings=["Target=src/"], qualification="Report findings.")
    assert spec.rendered_prompt == "Inspect src/. BUT: Report findings."
    assert spec.config.selector == "test[agnostic]"


def test_facade_shows_and_prepares_complete_builtin_help(tmp_path, load_catalog):
    launcher = standalone_module.StandaloneLauncher(load_catalog(tmp_path))
    payload = launcher.show_action("help")
    assert payload["selector"] == "help[agnostic]"
    assert payload["action"]["gloss"] == catalog_module.HELP_GLOSS
    assert payload["action"]["reasoning_effort"] == "medium"
    assert payload["action"]["no_edits"] is True
    assert payload["action"]["requires_interactive"] is False
    guide_paths = [pathlib.Path(json.loads(line[2:])) for line in payload["action"]["prompt"].splitlines() if line.startswith("- ")]
    assert [path.name for path in guide_paths] == ["action_files.md", "codex_skill.md", "standalone_cli.md"]
    assert all(path.is_absolute() and path.is_file() for path in guide_paths)

    question = "How do repository overrides work?"
    spec = launcher.prepare_launch("help", qualification="  BUT: " + question + "  ")
    assert spec.config.selector == "help[agnostic]"
    assert spec.qualification == question
    assert spec.rendered_prompt.endswith("\n\nUser question: " + question)
    assert "BUT: " not in spec.rendered_prompt


def test_facade_resolves_languages_and_reports_ambiguity(tmp_path, complete, file_data, write_file, load_catalog):
    launcher = make_launcher(
        tmp_path,
        file_data,
        write_file,
        load_catalog,
        {"test": {"python": complete(prompt="Python."), "rust": complete(prompt="Rust.")}},
    )
    assert launcher.prepare_launch("test", language="python").rendered_prompt == "Python."
    assert launcher.prepare_launch("test[rust]").rendered_prompt == "Rust."
    with pytest.raises(diagnostics_module.PerformRequestError) as error:
        launcher.prepare_launch("test")
    assert error.value.status == "ambiguous_language"
    assert error.value.alternatives == ["test[python]", "test[rust]"]


def test_facade_preserves_partial_listing_when_precedence_is_incomplete():
    discovery = discovery_module.explicit_discovery([])
    diagnostics = [diagnostics_module.Diagnostic("error", "broken_source", "The source is broken.", fatality="catalog_fatal")]
    catalog = catalog_module.ActionCatalog({}, diagnostics, discovery, precedence_incomplete=True)
    launcher = standalone_module.StandaloneLauncher(catalog)
    assert launcher.precedence_incomplete is True
    assert launcher.list_actions("missing[agnostic]") == {"variants": [], "blocked_actions": [], "diagnostics": ["error: The source is broken. (discovery)"]}
    with pytest.raises(diagnostics_module.PerformRequestError) as error:
        launcher.prepare_launch("missing")
    assert error.value.status == "fatal_catalog"
    assert error.value.diagnostics == ["error: The source is broken. (discovery)"]

    help_payload = launcher.show_action("help")
    assert help_payload["selector"] == "help[agnostic]"
    assert help_payload["diagnostics"] == ["error: The source is broken. (discovery)"]
    assert launcher.prepare_launch("help", qualification="What is broken?").qualification == "What is broken?"
    with pytest.raises(diagnostics_module.PerformRequestError) as invalid_help:
        launcher.prepare_launch("help[python]")
    assert invalid_help.value.status == "not_found"
    assert invalid_help.value.alternatives == ["help[agnostic]"]
    with pytest.raises(diagnostics_module.PerformRequestError) as invalid_catalog_help:
        catalog.inspect("help[python]")
    assert invalid_catalog_help.value.status == "not_found"
    assert invalid_catalog_help.value.alternatives == ["help[agnostic]"]


@pytest.mark.parametrize(
    ("bindings", "status"),
    [
        ("not-a-list", "invalid_variable_argument"),
        (["missing-separator"], "invalid_variable_argument"),
        (["Target=one", "Target=two"], "duplicate_variable_argument"),
        (["%Target%=one"], "invalid_variable_argument"),
        (["=one"], "invalid_variable_argument"),
        (["1Target=one"], "invalid_variable_argument"),
        (["Target-Name=one"], "invalid_variable_argument"),
        (["caf\u00e9=one"], "invalid_variable_argument"),
    ],
)
def test_shared_variable_binding_parser_reports_stable_errors(bindings, status):
    with pytest.raises(diagnostics_module.PerformRequestError) as error:
        validation_module.parse_variable_bindings(bindings)
    assert error.value.status == status


def test_invalid_override_stays_blocked_after_valid_replacement(tmp_path, complete, file_data, write_file, load_catalog):
    write_file(tmp_path, file_data(actions={"sample": {"agnostic": complete(), "python": {"prompt": "Python variant."}}}), "10-base.json")
    write_file(tmp_path, file_data(actions={"sample": {"agnostic": complete(prompt=42)}}), "20-invalid.json")
    write_file(tmp_path, file_data(actions={"sample": {"agnostic": complete(prompt="Higher-priority replacement.")}}), "30-replacement.json")
    launcher = standalone_module.StandaloneLauncher(load_catalog(tmp_path))

    assert launcher.list_actions()["blocked_actions"] == ["sample"]
    for request in ("sample", "sample[agnostic]"):
        for operation in (launcher.list_actions, launcher.prepare_launch):
            with pytest.raises(diagnostics_module.PerformRequestError) as error:
                operation(request)
            assert error.value.status == "invalid_override"
    assert [row["selector"] for row in launcher.list_actions("sample", language="python")["variants"]] == ["sample[python]"]
    assert launcher.prepare_launch("sample[python]").rendered_prompt == "Python variant."


def test_dependent_sibling_blocks_stale_base_but_can_use_a_fresh_one(tmp_path, complete, file_data, write_file, load_catalog):
    write_file(tmp_path, file_data(actions={"sample": {"agnostic": complete(), "python": {"gloss": "Partial variant"}, "ruby": complete(prompt="Complete sibling.")}}), "10-base.json")
    write_file(tmp_path, file_data(actions={"sample": {"agnostic": complete(no_edits="invalid")}}), "20-invalid.json")
    stale = load_catalog(tmp_path)
    launcher = standalone_module.StandaloneLauncher(stale)
    assert [row["selector"] for row in launcher.list_actions()["variants"] if row["name"] == "sample"] == ["sample[ruby]"]
    assert stale.inspect("sample[ruby]").base_prompt == "Complete sibling."
    for operation in (stale.inspect, launcher.list_actions, launcher.prepare_launch):
        with pytest.raises(diagnostics_module.PerformRequestError) as error:
            operation("sample[python]")
        assert error.value.status == "invalid_override"

    write_file(tmp_path, file_data(actions={"sample": {"agnostic": complete(prompt="Fresh base.")}}), "30-replacement.json")
    fresh = load_catalog(tmp_path)
    launcher = standalone_module.StandaloneLauncher(fresh)
    assert [row["selector"] for row in launcher.list_actions()["variants"] if row["name"] == "sample"] == ["sample[python]", "sample[ruby]"]
    assert fresh.inspect("sample[python]").base_prompt == "Fresh base."
    assert launcher.prepare_launch("sample[python]").rendered_prompt == "Fresh base."
    with pytest.raises(diagnostics_module.PerformRequestError) as error:
        fresh.inspect("sample[agnostic]")
    assert error.value.status == "invalid_override"

    write_file(tmp_path, file_data(ignore_actions=["sample"]), "40-ignore.json")
    ignored = load_catalog(tmp_path)
    assert [row.selector for row in ignored.list_actions()] == ["help[agnostic]"]
    assert ignored.blocked_action_names() == ["sample"]
    with pytest.raises(diagnostics_module.PerformRequestError) as error:
        ignored.catalogue_entries()
    assert error.value.status == "invalid_override"


def test_facade_resolves_only_once_per_action(tmp_path, complete, file_data, write_file, load_catalog, monkeypatch):
    launcher = make_launcher(tmp_path, file_data, write_file, load_catalog, {"sample": {"agnostic": complete()}})
    select_entry = catalog_module.ActionCatalog._select_entry
    calls = []

    def spy(catalog, name, language=None):
        calls.append((name, language))
        return select_entry(catalog, name, language)

    monkeypatch.setattr(catalog_module.ActionCatalog, "_select_entry", spy)
    assert launcher.show_action("sample[agnostic]")["selector"] == "sample[agnostic]"
    assert launcher.prepare_launch("sample", language="agnostic").config.selector == "sample[agnostic]"
    assert calls == [("sample", "agnostic"), ("sample", "agnostic")]
