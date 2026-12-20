"""Talk to the agent over its private socket."""
import json
import socket

from . import paths


class AgentError(Exception):
    pass


class NotRunning(AgentError):
    pass


def ask(do, timeout=30, **args):
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect(paths.agent_socket())
            s.sendall((json.dumps({"do": do, **args}) + "\n").encode())
            with s.makefile("rb") as f:
                line = f.readline()
    except OSError as e:
        raise NotRunning("The NeurAiWave agent is not running.") from e
    if not line:
        raise NotRunning("The NeurAiWave agent closed the connection.")
    r = json.loads(line)
    if not r.pop("ok"):
        raise AgentError(r["error"])
    return r
