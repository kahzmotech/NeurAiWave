"""Where things live."""
import os
import sys

DEMO = bool(os.environ.get("NEURAIWAVE_DEMO"))


def _private(path):
    os.makedirs(path, mode=0o700, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def run_dir():
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return _private(os.environ.get("NEURAIWAVE_RUN") or os.path.join(base, "neuraiwave"))


def data_dir():
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return _private(os.environ.get("NEURAIWAVE_DATA") or os.path.join(base, "neuraiwave"))


def model_dir():
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.environ.get("NEURAIWAVE_MODELS") or os.path.join(base, "neuraiwave-models")


def agent_socket():
    return os.path.join(run_dir(), "agent.sock")


def launcher():
    """Start of a command that runs another part of NeurAiWave."""
    return [sys.executable, "-I", os.path.join(os.path.dirname(__file__), "..", "run.py")]
