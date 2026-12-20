import os
import signal
import subprocess
import sys
import tempfile
import time

USAGE = """Usage: neuraiwave [command]

  dashboard   open the dashboard (default)
  check       open the stroke-sign check now
  demo        try everything with an invented person, no setup needed
  pet         show the desktop pet
  status      print a short status
  doctor      find problems and say how to fix them
  start       start the background agent if it is not running
  version     print the version
  agent       run the background agent (started when you log in)
  capture     run the keyboard service (started by systemd)"""


def demo():
    from .agent import launcher
    for s in (signal.SIGTERM, signal.SIGHUP):  # clean up below even when stopped from outside
        signal.signal(s, lambda *_: sys.exit(1))
    with tempfile.TemporaryDirectory(prefix="neuraiwave-demo-") as d:
        env = dict(os.environ, NEURAIWAVE_DEMO="1", NEURAIWAVE_RUN=d + "/run", NEURAIWAVE_DATA=d + "/data")
        agent, window, pet = subprocess.Popen([*launcher(), "agent"], env=env), None, None
        try:
            for _ in range(100):
                if os.path.exists(d + "/run/agent.sock") or agent.poll() is not None:
                    break
                time.sleep(.1)
            pet = subprocess.Popen([*launcher(), "pet-window"], env=env)
            window = subprocess.Popen([*launcher(), "dashboard"], env=env)
            window.wait()
        finally:
            for p in (window, pet):
                if p:
                    p.terminate()
                    p.wait(10)
            agent.terminate()
            agent.wait(10)


def status():
    from .client import AgentError, ask
    try:
        s = ask("status")
    except AgentError as e:
        sys.exit(str(e))
    print(f"State: {s['state']}")
    print(f"NeurAiWave network: {'blocked by the kernel' if s['network_blocked'] else 'NOT BLOCKED'}")
    print(f"Computer online: {'yes' if s['online'] else 'no'}")
    print(f"Medical model: {s['model']}")
    if "today" in s:
        print(f"Keystrokes today: {s['today']:,}")
        print(f"Result: {s['level']}")


def pet():
    from .client import AgentError, ask
    try:
        ask("pet_set", values={"on": True})
        new = ask("pet")["state"] == "new"
    except AgentError as e:
        sys.exit(str(e))
    print("Open NeurAiWave and finish the setup first." if new else "Nawi appears in a few seconds.")


def start():
    from .service import start as go
    sys.exit(go() or 0)


def version():
    from . import __version__
    print(f"NeurAiWave {__version__}\nCopyright (c) 2026 Minhajul Hossain. Free for noncommercial use only.")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "dashboard"
    if cmd == "capture":
        from .capture import main as go
    elif cmd == "agent":
        from .agent import main as go
    elif cmd == "dashboard":
        from .ui.app import main as go
    elif cmd in ("emergency", "check"):
        from .ui.emergency import main as go
    elif cmd == "demo":
        go = demo
    elif cmd == "pet-window":
        from .ui.petwindow import main as go
    elif cmd in ("status", "start", "pet"):
        go = {"status": status, "start": start, "pet": pet}[cmd]
    elif cmd in ("version", "--version"):
        go = version
    elif cmd == "doctor":
        from .doctor import main as check
        go = lambda: check("--needs" in sys.argv[2:])
    else:
        print(USAGE)
        sys.exit(0 if cmd in ("help", "-h", "--help") else 2)
    go()


if __name__ == "__main__":
    main()
