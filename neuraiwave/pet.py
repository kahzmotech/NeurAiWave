"""What the desktop pet shows, decided from the agent's answer. No GTK here.

The pet floats over other windows, where anyone can look. So it never shows a
result, only that there is something to read.
"""
import json
import os

DEFAULTS = {"on": True, "size": 3, "x": None, "y": None}
SIZES = {"Small": 2, "Medium": 3, "Large": 4}
TYPING, AWAKE, RELAXED = 2, 60, 5 * 60      # seconds since the last key
BREAK_SHOWN = 90
NEWS = 12                                   # how long the bubble stays when something starts


def load(path):
    """Kept apart from the encrypted records, because it is needed while they are locked."""
    try:
        with open(path) as f:
            d = json.load(f)
        return {**DEFAULTS, **{k: v for k, v in d.items() if valid(k, v)}}
    except (OSError, ValueError, AttributeError):
        return dict(DEFAULTS)


def valid(key, value):
    if key == "on":
        return type(value) is bool
    if key == "size":
        return type(value) is int and value in SIZES.values()
    return key in ("x", "y") and (value is None or type(value) is int and abs(value) < 100_000)


def save(path, values):
    fd = os.open(path + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(values, f)
    os.replace(path + ".new", path)


def scene(s):
    """Agent's answer (None if it is gone) -> (scene, what the bubble says, show the bubble: always, news or hover)."""
    if s is None:
        return "problem", "NeurAiWave has stopped. Nothing is recorded.", "news"
    if s["alert"]:
        return ("emergency", f"Your typing changed suddenly. Are you OK?\nUnwell? Call {s['number']} yourself.\n"
                "I cannot call for you.\nClick me for the quick check.", "always")
    if s["state"] == "locked":
        return "locked", "Locked, so nothing is recorded. Click me to unlock.", "news"
    if s["trouble"] or s["state"] in ("error", "no-capture"):
        return "problem", s["trouble"] or "I cannot hear the keyboard. Click me to see why.", "news"
    if s["state"] == "paused":
        return "paused", "Paused. I am not looking.", "news"
    if s["break"]:
        return "stretch", "Time for a short break. Stretch with me!", "always"
    if s["idle"] < TYPING:
        return "type", "Measuring your rhythm, never your words.", "hover"
    if s["missed"]:
        return "message", "An earlier check was not answered. Click me to look.", "news"
    if s["explaining"]:
        return "think", "Reading up on your result, on this computer only.", "news"
    if s["unread"]:
        return "message", "I have something for you to read. Click me.", "news"
    if s["idle"] < AWAKE:
        return "watch", "Waiting for you to type.", "hover"
    if s["idle"] < RELAXED:
        return "relax", f"Tea time. {s['today']:,} keys today.", "hover"
    return "sleep", "Asleep until you type again.", "hover"


def pace(milliseconds, rate):
    """Faster typing, faster paws. rate: keys in the last 5 seconds."""
    return round(milliseconds * max(.65, min(1.6, 18 / max(rate, 1))))
