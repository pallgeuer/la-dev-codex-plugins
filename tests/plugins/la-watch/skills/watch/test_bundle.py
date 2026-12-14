"""Watch skill and hook ownership in copied marketplace plugin bundles."""

import json
import pathlib
import shlex
import shutil

import pytest

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[5]


@pytest.fixture
def plugin_sources():
    marketplace = json.loads((REPOSITORY_ROOT / ".agents/plugins/marketplace.json").read_text(encoding="utf-8"))
    return {plugin["name"]: REPOSITORY_ROOT / plugin["source"]["path"] for plugin in marketplace["plugins"]}


def test_watch_hooks_and_skill_belong_to_watch_only(plugin_sources, tmp_path):
    """Detect missing or duplicate skill and hook declarations after packaging."""
    events = []
    for name, source in plugin_sources.items():
        plugin = tmp_path / name
        shutil.copytree(source, plugin, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        watch_skill = plugin / "skills/watch/SKILL.md"
        assert watch_skill.is_file() == (name == "la-watch")
        for manifest in (plugin / "hooks/hooks.json", plugin / ".codex-plugin/hooks.json"):
            if not manifest.is_file():
                continue
            for event, registrations in json.loads(manifest.read_text(encoding="utf-8"))["hooks"].items():
                for registration in registrations:
                    for handler in registration["hooks"]:
                        if handler["type"] != "command" or "skills/watch/scripts/watch.py" not in handler["command"]:
                            continue
                        assert name == "la-watch"
                        assert manifest == plugin / "hooks/hooks.json"
                        command = [argument.replace("${PLUGIN_ROOT}", str(plugin)) for argument in shlex.split(handler["command"])]
                        assert command == ["python3", "-I", str(watch_skill.parent / "scripts/watch.py"), "hook"]
                        assert pathlib.Path(command[2]).is_file()
                        events.append((name, event))
    assert sorted(events) == [("la-watch", "SessionStart"), ("la-watch", "UserPromptSubmit")]


def test_watch_fingerprint_inputs_stay_inside_the_standalone_payload(plugin_sources):
    """Keep other plugins and their documents outside Watch's installed bundle."""
    watch = plugin_sources["la-watch"].resolve()
    assert not plugin_sources["la-watch"].is_symlink()
    for name, source in plugin_sources.items():
        if name != "la-watch":
            other = source.resolve()
            assert watch != other
            assert watch not in other.parents
            assert other not in watch.parents

    files = set()
    for path in watch.rglob("*"):
        relative = path.relative_to(watch)
        if "__pycache__" in relative.parts or path.suffix == ".pyc":
            continue
        assert not path.is_symlink()
        if not path.is_dir():
            assert path.is_file()
            files.add(relative.as_posix())
    assert files == {
        ".codex-plugin/plugin.json",
        ".codexignore",
        "LICENSE",
        "README.md",
        "SECURITY.md",
        "assets/composer-icon.svg",
        "assets/logo-dark.svg",
        "assets/logo.svg",
        "hooks/hooks.json",
        "skills/watch/SKILL.md",
        "skills/watch/references/conditions.md",
        "skills/watch/references/internals.md",
        "skills/watch/references/operations.md",
        "skills/watch/references/workflow.md",
        "skills/watch/scripts/watch.py",
    }
