"""Supervise one loopback OpenSSH tunnel and a dedicated Remmina connection."""

import argparse
import contextlib
import os
import pathlib
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
import uuid


class ConnectionProblem(Exception):
    """The selected connection cannot start or remain usable."""


def absolute_path(value):
    """Return an explicitly selected absolute path."""
    path = pathlib.Path(value)
    if not path.is_absolute():
        raise argparse.ArgumentTypeError("Use an absolute path")
    return path


def port_number(value):
    """Parse a TCP port."""
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("Use a port between 1 and 65535")
    return port


def arguments(argv):
    """Require the executable and profile settings for this connection."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("ssh", "identity", "ss", "viewer", "profile", "profile-scratch"):
        parser.add_argument("--" + name, type=absolute_path, required=True)
    parser.add_argument("--host-alias", required=True)
    parser.add_argument("--ssh-host", required=True)
    parser.add_argument("--ssh-user", required=True)
    parser.add_argument("--ssh-port", default=22, type=port_number)
    parser.add_argument("--viewer-app-id-prefix", required=True)
    parser.add_argument("--local-port", required=True, type=port_number)
    parser.add_argument("--remote-port", required=True, type=port_number)
    settings = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", settings.host_alias):
        parser.error("Use a literal SSH alias beginning with a letter or digit")
    if not re.fullmatch(r"[A-Za-z0-9:.][A-Za-z0-9:.-]*", settings.ssh_host):
        parser.error("Use a literal hostname or numeric address")
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", settings.ssh_user):
        parser.error("Use the selected destination account name")
    prefix = settings.viewer_app_id_prefix
    if len(prefix) > 219 or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z_][A-Za-z0-9_-]*)+", prefix):
        parser.error("Use a reverse-DNS prefix that leaves room for a per-run viewer ID")
    return settings


def checked_profile(path, endpoint):
    """Read and validate the same, case-sensitive bytes the viewer will open."""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ConnectionProblem("Select a regular Remmina profile")
        data = stream.read()
    if b"\x00" in data:
        raise ConnectionProblem("The Remmina profile contains a NUL byte")
    profile = {}
    in_group = False
    for raw_line in data.decode("utf-8").split("\n"):
        line = raw_line[:-1] if raw_line.endswith("\r") else raw_line
        if not line.strip() or line.startswith("#"):
            continue
        if line == "[remmina]" and not in_group:
            in_group = True
            continue
        match = re.fullmatch(r"([A-Za-z0-9_][A-Za-z0-9_.-]*)=([^\x00\r\n]*)", line)
        if not in_group or not match or match[1] in profile:
            raise ConnectionProblem("Use one [remmina] group with unique, unindented key=value lines")
        profile[match[1]] = match[2]

    required = {"protocol": "RDP", "server": endpoint, "security": "tls"}
    if any(profile.get(key) != value for key, value in required.items()):
        raise ConnectionProblem("The Remmina profile must use RDP over TLS at the selected local endpoint")
    if profile.get("cert_ignore") not in ("0", "false"):
        raise ConnectionProblem("Explicitly enable certificate verification in the Remmina profile")
    if profile.get("ssh_tunnel_enabled") not in ("0", "false"):
        raise ConnectionProblem("Explicitly disable Remmina's own SSH tunnel for this profile")
    for key, value in profile.items():
        normalized = key.lower()
        if value and ("password" in normalized or normalized in ("precommand", "postcommand")):
            raise ConnectionProblem("Use a prompt-only profile without saved passwords or launch commands")
    return data


def ssh_command(settings, endpoint):
    """Build the foreground OpenSSH command for this one forward."""
    options = [
        "BatchMode=yes",
        "StrictHostKeyChecking=yes",
        "ForwardAgent=no",
        "GatewayPorts=no",
        "ExitOnForwardFailure=yes",
        "PermitLocalCommand=no",
        "ControlMaster=no",
        "ControlPath=none",
        "IdentitiesOnly=yes",
        "HostKeyAlias=" + settings.host_alias,
        "HostName=" + settings.ssh_host,
        "ConnectTimeout=10",
        "ServerAliveInterval=30",
        "ServerAliveCountMax=3",
    ]
    command = [str(settings.ssh), "-F", "/dev/null", "-NT", "-p", str(settings.ssh_port), "-l", settings.ssh_user, "-i", str(settings.identity)]
    for option in options:
        command.extend(["-o", option])
    return [*command, "-L", "{}:127.0.0.1:{}".format(endpoint, settings.remote_port), settings.host_alias]


def owns_listener(tool, endpoint, pid):
    """Check that the foreground SSH child owns the exact loopback listener."""
    result = subprocess.run(
        [str(tool), "-H", "-lntp", "sport = :" + endpoint.rsplit(":", 1)[1]],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        universal_newlines=True,
        timeout=2,
        check=True,
    )
    marker = re.compile(r"\bpid=" + str(pid) + r"(?:,|\))")
    for line in result.stdout.splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and fields[3] == endpoint and marker.search(fields[5]):
            return True
    return False


def stop_child(process):
    """Terminate only a child owned by this invocation, then reap it."""
    if process is None or process.poll() is not None:
        return
    with contextlib.suppress(ProcessLookupError):
        process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            process.kill()
        process.wait(timeout=2)


def start_viewer(settings, endpoint, profile_path, tunnel, stop):
    """Wait for the owned listener before starting the dedicated viewer."""
    deadline = time.monotonic() + 15
    while not stop():
        if tunnel.poll() is not None:
            raise ConnectionProblem("SSH exited before creating the forward. Review the SSH diagnostics")
        if time.monotonic() >= deadline:
            raise ConnectionProblem("SSH did not create an owned loopback listener in time")
        if owns_listener(settings.ss, endpoint, tunnel.pid) and not stop() and tunnel.poll() is None:
            return subprocess.Popen(
                [
                    str(settings.viewer),
                    "--gapplication-app-id=" + settings.viewer_app_id_prefix + ".Run" + uuid.uuid4().hex,
                    "--no-tray-icon",
                    "--connect",
                    str(profile_path),
                ],
                stdin=subprocess.DEVNULL,
            )
        time.sleep(0.1)
    return None


def run(settings, stop):
    """Validate and privately pin the profile for a single supervised connection."""
    endpoint = "127.0.0.1:{}".format(settings.local_port)
    # Check types before opening configuration, and trust only reviewed user inputs.
    if not settings.identity.is_file():
        raise ConnectionProblem("Select a regular SSH identity file")
    profile = checked_profile(settings.profile, endpoint)
    agent = os.environ.get("SSH_AUTH_SOCK")
    if not agent:
        raise ConnectionProblem("The desktop agent socket is absent from the service environment")
    info = pathlib.Path(agent).stat()
    if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
        raise ConnectionProblem("The desktop agent socket is unavailable for this account")
    if stop():
        return

    scratch = settings.profile_scratch.lstat()
    if not stat.S_ISDIR(scratch.st_mode) or stat.S_IMODE(scratch.st_mode) != 0o700 or scratch.st_uid != os.getuid():
        raise ConnectionProblem("Select a private 0700 profile scratch directory owned by this account")
    with tempfile.TemporaryDirectory(prefix="remmina-", dir=str(settings.profile_scratch)) as directory:
        profile_path = pathlib.Path(directory) / "connection.remmina"
        fd = os.open(profile_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(profile)
        supervise(settings, endpoint, profile_path, stop)


def supervise(settings, endpoint, profile_path, stop):
    """Keep the tunnel and profile available while the dedicated viewer is running."""
    if stop():
        return
    tunnel = subprocess.Popen(ssh_command(settings, endpoint), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    viewer = None
    try:
        viewer = start_viewer(settings, endpoint, profile_path, tunnel, stop)
        while viewer is not None and not stop():
            status = viewer.poll()
            if status is not None:
                if status:
                    raise ConnectionProblem("The dedicated Remmina viewer exited with an error")
                return
            if tunnel.poll() is not None:
                raise ConnectionProblem("SSH exited while the viewer was connected")
            time.sleep(0.2)
    finally:
        try:
            stop_child(viewer)
        finally:
            stop_child(tunnel)


def main(argv=None):
    """Run as the foreground process of an approved user service."""
    settings = arguments(argv)
    stopped = False

    def request_stop(_signum, _frame):
        nonlocal stopped
        stopped = True

    def stop():
        return stopped

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    try:
        run(settings, stop)
    except (ConnectionProblem, OSError, subprocess.SubprocessError, UnicodeError) as error:
        print("Remote desktop: {}".format(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
