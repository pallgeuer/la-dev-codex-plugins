"""Offline behavior and discovery checks for optional workspace starters."""

import configparser
import html
import json
import os
import pathlib
import plistlib
import re
import runpy
import shlex
import shutil
import socket
import stat
import subprocess
import sys
import time
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEMPLATES = pathlib.Path("docs/guides/computer_workspace/templates")
ASSETS = ROOT / TEMPLATES / "automation/desktop-integrations"
CODEX_LOGIN = ROOT / TEMPLATES / "automation/codex-login"
PROFILE = "[remmina]\nprotocol=RDP\nserver=127.0.0.1:12345\nsecurity=tls\ncert_ignore=0\nssh_tunnel_enabled=0\n"


def executable(path, lines):
    path.write_text("#!/bin/sh\n" + lines, encoding="utf-8")
    path.chmod(0o700)
    return path


@pytest.mark.parametrize(("session", "tool", "flag"), [("wayland", "kscreen-doctor", "--dpms off"), ("x11", "xset", "dpms force off")])
@pytest.mark.parametrize(("lock", "active"), [(True, True), (False, True), (True, False)])
def test_screen_standby_requires_confirmed_lock(tmp_path, session, tool, flag, lock, active):
    log = tmp_path / "log"
    executable(tmp_path / "timeout", 'shift 2\nexec "$@"\n')
    executable(tmp_path / "sleep", "exit 0\n")
    executable(
        tmp_path / "qdbus6",
        'printf "%s\\n" "$3" >> "$TEST_LOG"\ncase "$3" in\n *.Lock) exit {} ;;\n *.GetActive) printf \'%s\\n\' {}; exit 0 ;;\n *) exit 2 ;;\nesac\n'.format(0 if lock else 1, str(active).lower()),
    )
    executable(tmp_path / tool, 'printf "standby %s\\n" "$*" >> "$TEST_LOG"\n')
    environment = dict(os.environ, XDG_SESSION_TYPE=session, PATH=str(tmp_path), TEST_LOG=str(log))
    result = subprocess.run(["/bin/bash", str(ASSETS / "kde-lock-screen-off.sh")], env=environment, capture_output=True, timeout=5, check=False)
    lines = log.read_text(encoding="utf-8").splitlines()
    assert lines[0].endswith(".Lock")
    if lock and active:
        assert result.returncode == 0
        assert lines[1].endswith(".GetActive")
        assert lines[2:] == ["standby " + flag]
    else:
        assert result.returncode == 1
        assert not any(line.startswith("standby ") for line in lines)
        if lock:
            assert lines[1].endswith(".GetActive")
        else:
            assert len(lines) == 1


def test_native_key_loader_uses_selected_agent_and_preserves_args(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    log = tmp_path / "key.log"
    key = tmp_path / "selected key"
    key.touch()
    prompt = executable(tmp_path / "native prompt", "exit 0\n")
    client = executable(
        tmp_path / "ssh-add",
        'printf "%s\\n" "$SSH_AUTH_SOCK" "$SSH_ASKPASS" "$@" > "$TEST_LOG"\nif read -r unused; then exit 9; fi\nexit 0\n',
    )
    args = [
        "/bin/sh",
        str(ASSETS / "kde-load-ssh-keys.sh"),
        str(client),
        str(prompt),
        str(tmp_path / "absent"),
        str(key),
    ]
    environment = dict(os.environ, SSH_AUTH_SOCK=str(tmp_path / "a"), TEST_LOG=str(log))
    with socket.socket(socket.AF_UNIX) as agent:
        agent.bind("a")
        result = subprocess.run(args, env=environment, input=b"must not be read\n", timeout=5, check=False)
        assert result.returncode == 0
        assert log.read_text(encoding="utf-8").splitlines() == [environment["SSH_AUTH_SOCK"], str(prompt), str(key)]
    environment.pop("SSH_AUTH_SOCK")
    assert subprocess.run(args, env=environment, capture_output=True, timeout=5, check=False).returncode == 1


def test_screen_failure_uses_optional_native_dialog_without_hiding_error(tmp_path):
    dialog_log = tmp_path / "dialog"
    release = tmp_path / "release"
    executable(tmp_path / "timeout", 'shift 3\nexec "$@"\n')
    executable(
        tmp_path / "kdialog",
        'printf "called\n" > "$DIALOG_LOG"\nwhile [ ! -e "$RELEASE" ]; do /bin/sleep 0.02; done\n',
    )
    environment = dict(os.environ, PATH=str(tmp_path), XDG_SESSION_TYPE="wayland", WAYLAND_DISPLAY="fixture", DIALOG_LOG=str(dialog_log), RELEASE=str(release))
    args = ["/bin/bash", str(ASSETS / "kde-lock-screen-off.sh")]
    try:
        result = subprocess.run(args, env=environment, capture_output=True, timeout=5, check=False)
        assert result.returncode == 1
        assert result.stderr.strip()
        deadline = time.monotonic() + 5
        while not dialog_log.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        assert dialog_log.is_file()
    finally:
        release.touch()
    dialog_log.unlink()
    environment.pop("WAYLAND_DISPLAY")
    environment.pop("DISPLAY", None)
    result = subprocess.run(args, env=environment, capture_output=True, timeout=5, check=False)
    assert result.returncode == 1
    assert result.stderr.strip()
    assert not dialog_log.exists()


def test_wrapper_passes_kdiff3_args_and_scope(tmp_path):
    log = tmp_path / "log"
    application = executable(tmp_path / "packaged KDiff3", 'printf "%s\\n" "$QT_QPA_PLATFORM" "$@" > "$TEST_LOG"\n')
    source = (ASSETS / "kdiff3-xwayland.sh.in").read_text(encoding="utf-8")
    wrapper = tmp_path / "wrapper"
    wrapper.write_text(source.replace("{{KDIFF3_EXECUTABLE_SHELL_WORD}}", shlex.quote(str(application))), encoding="utf-8")
    args = ["/bin/sh", str(wrapper), "--", "first file", "literal $(command)"]
    subprocess.run(args, env=dict(os.environ, TEST_LOG=str(log)), check=True, timeout=5)
    assert log.read_text(encoding="utf-8").splitlines() == ["xcb", *args[2:]]


def test_selected_desktop_entry_validates(tmp_path):
    validator = shutil.which("desktop-file-validate")
    if not validator:
        pytest.skip("desktop-file-validate unavailable")
    source = (ASSETS / "application.desktop.in").read_text(encoding="utf-8")
    desktop = tmp_path / "remote.desktop"
    desktop.write_text(
        source.replace("{{DESKTOP_NAME}}", "Remote desktop").replace("{{DESKTOP_EXEC}}", '"/test path/viewer" "/test path/viewer profile"'),
        encoding="utf-8",
    )
    subprocess.run([validator, str(desktop)], check=True, timeout=5)


def tunnel_namespace():
    return runpy.run_path(str(ASSETS / "remmina-tunnel.py"))


@pytest.mark.parametrize("profile_value", ["cert_ignore=1", "ssh_tunnel_enabled=true", "security=nla", "server=0.0.0.0:12345"])
def test_tunnel_rejects_mismatched_profile(tmp_path, profile_value):
    namespace = tunnel_namespace()
    profile = tmp_path / "profile"
    required = {"protocol": "RDP", "server": "127.0.0.1:12345", "security": "tls", "cert_ignore": "0", "ssh_tunnel_enabled": "0"}
    profile.write_text("[remmina]\n" + "\n".join("{}={}".format(*item) for item in required.items()), encoding="utf-8")
    namespace["checked_profile"](profile, required["server"])
    name, value = profile_value.split("=", 1)
    required[name] = value
    profile.write_text("[remmina]\n" + "\n".join("{}={}".format(*item) for item in required.items()), encoding="utf-8")
    with pytest.raises(namespace["ConnectionProblem"]):
        namespace["checked_profile"](profile, "127.0.0.1:12345")


@pytest.mark.parametrize(
    "contents",
    [
        PROFILE.replace("security=tls", "Security=tls"),
        "[DEFAULT]\nsecurity=tls\n" + PROFILE.replace("security=tls\n", ""),
        PROFILE + "note=visible\n cert_ignore=1\n",
        PROFILE + "note=visible\n ssh_tunnel_enabled=1\n",
        PROFILE + "server=127.0.0.1:54321\n",
        PROFILE + "password=saved-value\n",
        PROFILE + "precommand=some-command\n",
    ],
)
def test_profile_refuses_inherited_ambiguous_or_secret_settings(tmp_path, contents):
    namespace = tunnel_namespace()
    profile = tmp_path / "profile"
    profile.write_text(contents, encoding="utf-8")
    with pytest.raises(namespace["ConnectionProblem"]):
        namespace["checked_profile"](profile, "127.0.0.1:12345")


def test_tunnel_only_connects_after_owned_listener(monkeypatch, tmp_path):
    namespace = tunnel_namespace()
    ready = namespace["start_viewer"]
    settings = types.SimpleNamespace(viewer=tmp_path / "viewer", viewer_app_id_prefix="org.example.Dedicated", profile="profile", ss="ss")
    process = types.SimpleNamespace(pid=123, poll=lambda: None)
    outputs = iter(
        [
            'LISTEN 0 128 127.0.0.1:12345 0.0.0.0:* users:(("ssh",pid=1234,fd=3))',
            'LISTEN 0 128 127.0.0.1:12345 0.0.0.0:* users:(("ssh",pid=123,fd=3))',
        ]
    )
    monkeypatch.setattr(subprocess, "run", lambda *_args, **_kwargs: types.SimpleNamespace(stdout=next(outputs)))
    calls = []
    viewer = object()

    def popen(argv, **kwargs):
        calls.append((argv, kwargs))
        return viewer

    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setitem(ready.__globals__, "time", types.SimpleNamespace(monotonic=lambda: 0, sleep=lambda _delay: None))
    assert ready(settings, "127.0.0.1:12345", "profile", process, lambda: False) is viewer
    assert len(calls) == 1
    assert calls[0][0][-2:] == ["--connect", "profile"]
    monkeypatch.setitem(ready.__globals__, "owns_listener", lambda *_args: True)
    assert ready(settings, "127.0.0.1:12345", "profile", process, lambda: False) is viewer
    first_id, second_id = (argv[1] for argv, _ in calls)
    assert first_id.startswith("--gapplication-app-id=org.example.Dedicated.Run")
    assert second_id.startswith("--gapplication-app-id=org.example.Dedicated.Run")
    assert first_id != second_id
    assert ready(settings, "127.0.0.1:12345", "profile", process, lambda: True) is None


def test_tunnel_exits_when_ssh_fails_or_listener_never_appears(monkeypatch):
    namespace = tunnel_namespace()
    ready = namespace["start_viewer"]
    settings = types.SimpleNamespace(ss="ss")
    monotonic = iter([0, 0, 16])
    monkeypatch.setitem(ready.__globals__, "time", types.SimpleNamespace(monotonic=lambda: next(monotonic), sleep=lambda _: None))
    monkeypatch.setitem(ready.__globals__, "owns_listener", lambda *_args: False)
    with pytest.raises(namespace["ConnectionProblem"], match="in time"):
        ready(settings, "127.0.0.1:1", "profile", types.SimpleNamespace(pid=9, poll=lambda: None), lambda: False)
    monkeypatch.setitem(ready.__globals__, "time", types.SimpleNamespace(monotonic=lambda: 0))
    with pytest.raises(namespace["ConnectionProblem"], match="exited"):
        ready(settings, "127.0.0.1:1", "profile", types.SimpleNamespace(pid=9, poll=lambda: 255), lambda: False)


@pytest.mark.parametrize(("viewer_status", "tunnel_status"), [(0, None), (1, None), (None, 255)])
def test_supervisor_reaps_only_owned_children(tmp_path, monkeypatch, viewer_status, tunnel_status):
    namespace = tunnel_namespace()
    supervise = namespace["run"]
    profile = tmp_path / "profile"
    profile.write_text(PROFILE, encoding="utf-8")
    profile_scratch = tmp_path / "private"
    profile_scratch.mkdir(mode=0o700)
    identity = tmp_path / "identity"
    identity.touch()
    settings = types.SimpleNamespace(
        local_port=12345,
        remote_port=3389,
        profile=profile,
        profile_scratch=profile_scratch,
        identity=identity,
        ssh="ssh",
        host_alias="known-host",
        ssh_host="lab.example",
        ssh_port=22,
        ssh_user="reader",
    )
    children = []

    class Child:
        def __init__(self, value):
            self.value = value

        def poll(self):
            return self.value

        def terminate(self):
            children.append(self)

        def wait(self, *, timeout):
            assert timeout == 2

    tunnel, viewer = Child(tunnel_status), Child(viewer_status)
    commands = []

    def launch(argv, **_kwargs):
        commands.append(argv)
        return tunnel

    monkeypatch.setattr(subprocess, "Popen", launch)

    def read_snapshot(_settings, _endpoint, snapshot, _tunnel, _stop):
        profile.write_text(PROFILE.replace("security=tls", "security=nla"), encoding="utf-8")
        assert snapshot.read_text(encoding="utf-8") == PROFILE
        assert snapshot.parent.parent == profile_scratch
        assert stat.S_IMODE(snapshot.stat().st_mode) == 0o600
        assert stat.S_IMODE(snapshot.parent.stat().st_mode) == 0o700
        return viewer

    monkeypatch.setitem(supervise.__globals__, "start_viewer", read_snapshot)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "a"))
    with socket.socket(socket.AF_UNIX) as agent:
        agent.bind("a")
        if viewer_status == 0:
            supervise(settings, lambda: False)
        else:
            with pytest.raises(namespace["ConnectionProblem"]):
                supervise(settings, lambda: False)
    assert not list(profile_scratch.iterdir())
    assert children == [child for child in (viewer, tunnel) if child.poll() is None]
    assert commands[0][-3:] == ["-L", "127.0.0.1:12345:127.0.0.1:3389", "known-host"]
    assert "StrictHostKeyChecking=yes" in commands[0]
    assert "BatchMode=yes" in commands[0]
    assert "HostKeyAlias=known-host" in commands[0]
    assert commands[0][1:3] == ["-F", "/dev/null"]


def test_gpu_preview_uses_physical_identity_and_current_drm_assignment():
    namespace = runpy.run_path(str(ASSETS / "gpu_sensor_mapping.py"))
    gpu_a = "GPU-00000000-0000-0000-0000-000000000001"
    gpu_b = "GPU-00000000-0000-0000-0000-000000000002"
    assert namespace["pci_address"]("10000:e1:00.0") == "10000:e1:00.0"
    nvidia = namespace["nvidia_cards"](f"00000000:01:00.0, {gpu_a}\n\n00000000:21:00.0, {gpu_b}")
    selection = {
        "cards": [{"label": "GPU A", "pci": "0000:01:00.0", "uuid": gpu_a}, {"label": "GPU B", "pci": "0000:21:00.0", "uuid": gpu_b}],
        "metrics": ["usage"],
    }
    drm = namespace["drm_cards"]("0000:01:00.0 card2\n0000:21:00.0 card0\n")
    sensors = {"gpu/gpu0/usage", "gpu/gpu2/usage"}
    mapping = namespace["mapping"](selection, nvidia, drm, sensors)
    assert mapping["GPU A"]["sensors"] == ["gpu/gpu2/usage"]
    assert mapping["GPU B"]["sensors"] == ["gpu/gpu0/usage"]
    with pytest.raises(ValueError, match="DRM"):
        namespace["drm_cards"]("0000:01:00.0 card2\n0000:21:00.0 card2\n")
    with pytest.raises(namespace["NotReady"]):
        namespace["mapping"](selection, nvidia, drm, {"gpu/gpu0/usage"})
    with pytest.raises(namespace["NotReady"]):
        namespace["mapping"](selection, {"0000:01:00.0": gpu_a}, drm, sensors)
    with pytest.raises(namespace["NotReady"]):
        namespace["mapping"](selection, nvidia, {"0000:01:00.0": "card2"}, sensors)
    for nvidia_fixture, drm_fixture in (
        ({"0000:31:00.0": gpu_a}, drm),
        ({"0000:01:00.0": "GPU-00000000-0000-0000-0000-000000000003"}, drm),
        ({"0000:01:00.0": gpu_a, "0000:31:00.0": gpu_a}, drm),
        (nvidia, {"0000:01:00.0": "fake2"}),
        (nvidia, {"0000:01:00.0": "card2", "0000:31:00.0": "card2"}),
    ):
        with pytest.raises(namespace["MappingError"]) as error:
            namespace["mapping"](selection, nvidia_fixture, drm_fixture, sensors)
        assert not isinstance(error.value, namespace["NotReady"])


@pytest.mark.parametrize("value", ['"GPU-00000000-0000-0000-0000-000000000001', '"GPU-00000000-0000-0000-0000-\n000000000001"', "a" * 140000])
def test_gpu_inventory_rejects_malformed_csv_as_a_mapping_error(value):
    namespace = runpy.run_path(str(ASSETS / "gpu_sensor_mapping.py"))
    with pytest.raises(namespace["MappingError"]):
        namespace["nvidia_cards"]("0000:01:00.0, " + value)


@pytest.mark.parametrize("flags", [[], ["-I"]])
def test_gpu_preview_runs_as_a_copied_pair(tmp_path, flags):
    for name in ("gpu-sensor-preview.py", "gpu_sensor_mapping.py"):
        shutil.copyfile(ASSETS / name, tmp_path / name)
    (tmp_path / "selection.json").write_text(
        '{"cards": [{"label": "GPU A", "pci": "0000:01:00.0", "uuid": "GPU-00000000-0000-0000-0000-000000000001"}], "metrics": ["usage"]}',
        encoding="utf-8",
    )
    (tmp_path / "nvidia.csv").write_text("00000000:01:00.0, GPU-00000000-0000-0000-0000-000000000001\n", encoding="utf-8")
    (tmp_path / "drm.txt").write_text("0000:01:00.0 card2\n", encoding="utf-8")
    (tmp_path / "sensors.txt").write_text("gpu/gpu2/usage\n", encoding="utf-8")
    before = set(tmp_path.iterdir())
    result = subprocess.run(
        [sys.executable, *flags, "gpu-sensor-preview.py", "selection.json", "nvidia.csv", "drm.txt", "sensors.txt"],
        check=True,
        cwd=tmp_path,
        capture_output=True,
        timeout=5,
    )
    assert json.loads(result.stdout) == {"GPU A": {"pci": "0000:01:00.0", "drm": "card2", "sensors": ["gpu/gpu2/usage"]}}
    assert set(tmp_path.iterdir()) == before


def test_optional_diagnostics_copy_and_check_with_standard_library(tmp_path):
    examples = ROOT / TEMPLATES / "automation/diagnostic-examples"
    for resource in ("diagnostics.py", "test_diagnostics.py"):
        shutil.copyfile(examples / resource, tmp_path / resource)
    subprocess.run([sys.executable, "-B", "test_diagnostics.py"], check=True, cwd=tmp_path, timeout=10)


def test_optional_sources_are_discoverable_from_bundle_and_exist():
    guide = TEMPLATES / "automation.md"
    example = TEMPLATES / "automation/diagnostic-examples/README.md"
    desktop = TEMPLATES / "automation/desktop-integrations.md"
    source_text = (ROOT / guide).read_text(encoding="utf-8")
    for path in (desktop, example):
        assert str(path) in source_text
        assert (ROOT / path).is_file()
        document = (ROOT / path).read_text(encoding="utf-8")
        for destination in re.findall(r"\[[^\]]+\]\(([^)#]+)", document):
            if "://" not in destination:
                assert (ROOT / path.parent / destination).is_file()


def test_codex_login_starters_are_discoverable():
    recipe = ROOT / TEMPLATES.parent / "computer_workspace_recipe.md"
    index = ROOT / TEMPLATES / "README.md"
    guide = CODEX_LOGIN / "README.md"
    for source in (recipe, index):
        assert f"]({guide.relative_to(source.parent).as_posix()})" in source.read_text(encoding="utf-8")
    document = guide.read_text(encoding="utf-8")
    for name in ("codex-daemon.desktop.in", "codex-daemon.plist.in"):
        assert f"]({name})" in document
        assert (CODEX_LOGIN / name).is_file()


def assert_codex_desktop_uses_stub(text, stub):
    assert not any(character in '"\\$`%=' or ord(character) < 32 or ord(character) == 127 for character in str(stub))
    config = configparser.ConfigParser(interpolation=None)
    config.optionxform = lambda optionstr: optionstr
    config.read_string(text)
    assert config.sections() == ["Desktop Entry"]
    assert not config.defaults()
    entry = config["Desktop Entry"]
    assert entry.keys() <= {"Type", "Name", "Comment", "Exec", "Terminal"}
    assert entry["Type"] == "Application"
    assert entry["Exec"] == f'"{stub}" app-server daemon start'
    assert entry["Terminal"] == "false"


@pytest.fixture
def codex_desktop(tmp_path):
    stub = executable(tmp_path / "selected Codex", 'printf "%s\\n" "$@" > "$TEST_LOG.pending"\nmv "$TEST_LOG.pending" "$TEST_LOG"\n')
    template = (CODEX_LOGIN / "codex-daemon.desktop.in").read_text(encoding="utf-8")
    desktop = tmp_path / "codex-daemon.desktop"
    desktop.write_text(template.replace("{{CODEX_EXECUTABLE}}", str(stub)), encoding="utf-8")
    return desktop, stub


def test_codex_xdg_login_entry_preserves_absolute_executable_and_arguments(codex_desktop):
    desktop, stub = codex_desktop
    assert_codex_desktop_uses_stub(desktop.read_text(encoding="utf-8"), stub)


@pytest.mark.parametrize("change", ["executable", "dbus"])
def test_codex_xdg_fixture_rejects_unexpected_activation(codex_desktop, change):
    desktop, stub = codex_desktop
    text = desktop.read_text(encoding="utf-8")
    if change == "executable":
        text = text.replace(str(stub), "/unexpected/codex")
    else:
        text += "DBusActivatable=true\n"
    with pytest.raises(AssertionError):
        assert_codex_desktop_uses_stub(text, stub)


def test_codex_xdg_login_entry_passes_desktop_file_validation(codex_desktop):
    validator = shutil.which("desktop-file-validate")
    if not validator:
        pytest.skip("desktop-file-validate unavailable")
    desktop, _ = codex_desktop
    subprocess.run([validator, str(desktop)], check=True, timeout=5)


def test_codex_xdg_login_entry_passes_arguments_through_gio(tmp_path, codex_desktop):
    desktop_launcher = shutil.which("gio")
    if not (sys.platform.startswith("linux") and desktop_launcher):
        pytest.skip("Linux GIO desktop launcher unavailable")
    desktop, stub = codex_desktop
    trace = tmp_path / "arguments"
    environment = {
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path={tmp_path / 'unused-bus'}",
        "HOME": str(tmp_path),
        "PATH": "/usr/bin:/bin",
        "TEST_LOG": str(trace),
        "XDG_CONFIG_HOME": str(tmp_path),
        "XDG_DATA_HOME": str(tmp_path),
    }
    help_result = subprocess.run([desktop_launcher, "help", "launch"], env=environment, capture_output=True, check=False, timeout=5)
    if help_result.returncode:
        pytest.skip("GIO launch subcommand unavailable")
    assert_codex_desktop_uses_stub(desktop.read_text(encoding="utf-8"), stub)
    subprocess.run([desktop_launcher, "launch", str(desktop)], env=environment, capture_output=True, check=True, timeout=5)
    deadline = time.monotonic() + 5
    while not trace.exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert trace.is_file(), "GIO did not launch the disposable Codex stub"
    assert trace.read_text(encoding="utf-8").splitlines() == ["app-server", "daemon", "start"]


def test_codex_xdg_systemd_generator_reveals_fallback_after_removal(tmp_path, codex_desktop):
    generator_dirs = "/usr/lib/systemd/user-generators:/lib/systemd/user-generators"
    generator = shutil.which("systemd-xdg-autostart-generator", path=generator_dirs)
    if not generator:
        pytest.skip("systemd XDG autostart generator unavailable")
    desktop, _ = codex_desktop
    user_config, system_config = tmp_path / "user", tmp_path / "system"
    user_entry = user_config / "autostart" / desktop.name
    system_entry = system_config / "autostart" / desktop.name
    for entry in (user_entry, system_entry):
        entry.parent.mkdir(parents=True)
        shutil.copyfile(desktop, entry)
    environment = {"HOME": str(tmp_path), "XDG_CONFIG_HOME": str(user_config), "XDG_CONFIG_DIRS": str(system_config)}

    def generate(output):
        directories = [output / phase for phase in ("normal", "early", "late")]
        for directory in directories:
            directory.mkdir(parents=True)
        subprocess.run([generator, *map(str, directories)], env=environment, check=True, timeout=5)
        units = [unit for directory in directories for unit in directory.glob("*.service")]
        assert len(units) == 1
        return units[0].read_text(encoding="utf-8").splitlines()

    assert f"SourcePath={user_entry}" in generate(tmp_path / "installed")
    user_entry.unlink()
    assert f"SourcePath={system_entry}" in generate(tmp_path / "rollback")


@pytest.fixture(params=["Codex & Tools", "Codex\r & Tools"])
def codex_launchagent(tmp_path, request):
    stub = executable(tmp_path / request.param, 'printf "%s\\n" "$@" > "$TEST_LOG"\n')
    template = (CODEX_LOGIN / "codex-daemon.plist.in").read_text(encoding="utf-8")
    agent = tmp_path / "org.la-dev.codex-cli-daemon.plist"
    escaped_path = html.escape(str(stub), quote=False).replace("\r", "&#13;")
    agent.write_text(template.replace("{{CODEX_EXECUTABLE_XML}}", escaped_path), encoding="utf-8")
    return agent, stub


def test_codex_launchagent_decodes_and_passes_exact_arguments(tmp_path, codex_launchagent):
    agent, stub = codex_launchagent
    with agent.open("rb") as stream:
        job = plistlib.load(stream)
    assert job["Label"] == agent.stem
    assert job["LimitLoadToSessionType"] == "Aqua"
    assert job["RunAtLoad"] is True
    assert "KeepAlive" not in job
    assert job["AbandonProcessGroup"] is True
    assert job["ProgramArguments"] == [str(stub), "app-server", "daemon", "start"]

    trace = tmp_path / "arguments"
    subprocess.run(job["ProgramArguments"], env={"TEST_LOG": str(trace)}, check=True, timeout=5)
    assert trace.read_text(encoding="utf-8").splitlines() == ["app-server", "daemon", "start"]


@pytest.mark.skipif(sys.platform != "darwin", reason="requires Apple's plutil")
def test_codex_launchagent_passes_apple_plutil(codex_launchagent):
    agent, stub = codex_launchagent
    subprocess.run(["/usr/bin/plutil", "-lint", str(agent)], check=True, timeout=5)
    binary = subprocess.check_output(["/usr/bin/plutil", "-convert", "binary1", "-o", "-", str(agent)], timeout=5)
    assert plistlib.loads(binary)["ProgramArguments"] == [str(stub), "app-server", "daemon", "start"]
