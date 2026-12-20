"""Start the background agent, with systemd or without it."""
import os
import subprocess
import time

from . import client

UNIT = "neuraiwave-agent.service"
SESSION = ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_CURRENT_DESKTOP")


def has_systemd():
    return os.path.isdir("/run/systemd/system")


def running():
    try:
        client.ask("status", timeout=10)
        return True
    except client.NotRunning:
        return False
    except client.AgentError:
        return True


def _systemctl(*args):
    return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True, timeout=60)


def start(wait=10):
    """Returns "" when the agent runs, otherwise what went wrong."""
    from .agent import launcher
    if running():
        return ""
    try:
        if has_systemd() and _systemctl("cat", UNIT).returncode == 0:
            # Some window managers do not tell systemd about the screen, and the popup needs it
            _systemctl("import-environment", *[v for v in SESSION if v in os.environ])
            p = _systemctl("restart", UNIT)
            if p.returncode:
                return p.stderr.strip() or "systemd could not start the agent."
            hint = "See: journalctl --user -u neuraiwave-agent -n 30"
        else:
            subprocess.Popen([*launcher(), "agent"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
            hint = "Run this to see why: neuraiwave agent"
    except (OSError, subprocess.SubprocessError) as e:
        return f"The agent could not be started: {e}"
    for _ in range(wait * 5):
        if running():
            return ""
        time.sleep(.2)
    return f"The agent did not answer. {hint}"
