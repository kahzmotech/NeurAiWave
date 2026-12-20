"""Checks whether this computer can run NeurAiWave, and says how to fix what it finds.

Prints nothing about your typing or your results.
"""
import os
import platform
import shutil
import socket
import subprocess
import sys

MIN_PYTHON, MIN_GTK, MIN_ADW = (3, 12), (4, 14), (1, 5)
OK, WARN, BAD = "ok", "warn", "FAIL"


def dotted(v):
    return ".".join(map(str, v))


def needs():
    """Things without which nothing works. Also run by install.sh before it changes anything."""
    v = sys.version_info[:2]
    yield (OK if v >= MIN_PYTHON else BAD, f"Python {dotted(v)}", f"Python {dotted(MIN_PYTHON)} or newer is needed.")
    from . import netlock
    m = platform.machine()
    yield (OK if m in netlock.ARCHES else BAD, f"Processor {m}",
           "The network lock supports 64-bit processors of these kinds: " + ", ".join(netlock.ARCHES) + ".")
    yield (OK if sys.platform == "linux" else BAD, f"System {sys.platform}", "NeurAiWave needs Linux.")
    try:
        import cryptography
        yield OK, f"cryptography {cryptography.__version__}", ""
    except ImportError:
        yield BAD, "cryptography is missing", "Install your distribution's Python cryptography package."
    try:
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        from gi.repository import Adw, Gtk
        for name, have, least in (("GTK", (Gtk.get_major_version(), Gtk.get_minor_version()), MIN_GTK),
                                  ("libadwaita", (Adw.get_major_version(), Adw.get_minor_version()), MIN_ADW)):
            yield (OK if have >= least else BAD, f"{name} {dotted(have)}",
                   f"{name} {dotted(least)} or newer is needed. A newer release of your distribution has it.")
    except (ImportError, ValueError) as e:
        yield BAD, f"GTK 4 for Python is missing ({e})", "Install PyGObject, GTK 4 and libadwaita. See docs/INSTALL.md."


def lock_holds():
    """Tries the network lock in a child process, so this one stays free."""
    code = "import sys; sys.path.insert(0, sys.argv[1]); from neuraiwave import netlock; netlock.engage()"
    p = subprocess.run([sys.executable, "-I", "-c", code, os.path.join(os.path.dirname(__file__), "..")],
                       capture_output=True, text=True, timeout=30)
    return p.returncode == 0, (p.stderr.strip().splitlines() or [""])[-1]


def extras():
    from . import capture, keys, service
    good, why = lock_holds()
    yield OK if good else BAD, "Network lock", f"The kernel refused it, so NeurAiWave will not start: {why}"
    seal = keys.MachineSealer()
    yield (OK if seal.usable() else WARN, "Key sealed to this computer",
           "Not possible here (it needs systemd 256 or newer). NeurAiWave asks for a passphrase instead.")
    yield OK if shutil.which("notify-send") else WARN, "Notifications", "Install notify-send (libnotify) for reminders."
    if not service.has_systemd():
        yield WARN, "No systemd", "The keyboard service runs with fewer protections. See docs/THREAT_MODEL.md."
    who = capture.active_uid()
    yield (OK if who == os.getuid() else WARN, "You are the user at the screen",
           "Keys are only counted for whoever is logged in at the screen. systemd-logind or elogind must be running.")


def answers(path):
    """A socket file can outlive its program, so really connect."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(path)
        return True
    except OSError:
        return False


def services():
    from . import capture, client, service
    sock = os.environ.get("NEURAIWAVE_CAPTURE_SOCKET", capture.DEFAULT_SOCKET)
    yield (OK if answers(sock) else BAD, "Keyboard service",
           "It is not running. See: sudo journalctl -u neuraiwave-capture -n 30" if service.has_systemd()
           else "It is not running. Try: sudo rc-service neuraiwave-capture restart")
    try:
        s = client.ask("status")
    except client.AgentError as e:
        yield BAD, "Background agent", f"{e} Try: neuraiwave start"
        return
    yield OK, f"Background agent {s['version']}", ""
    yield OK if s["network_blocked"] else BAD, "Agent is cut off from the network", "Please report this as a security bug."
    yield OK if not s["error"] else BAD, "Your data", s["error"]
    hint = {"new": "Open NeurAiWave to finish the setup.", "locked": "Open NeurAiWave and enter your passphrase.",
            "paused": "Recording is paused in the dashboard.",
            "no-capture": "The keyboard service is not reachable."}.get(s["state"], "")
    yield WARN if hint else OK, f"State: {s['state']}", hint
    yield (OK if s["model"] == "ready" else WARN, f"Medical AI: {s['model']}",
           "Optional. Without it you get built-in explanations. See docs/INSTALL.md.")


def show(checks):
    bad = 0
    for level, what, fix in checks:
        print(f"[{level:>4}] {what}" + (f"\n       {fix}" if level != OK and fix else ""))
        bad += level == BAD
    return bad


def main(only_needs=False):
    bad = show(needs())
    if not only_needs and not bad:
        bad += show(extras()) + show(services())
    if not only_needs:
        print("\nEverything needed works." if not bad else f"\n{bad} problem{'s' * (bad > 1)} to fix.")
    sys.exit(bool(bad))
