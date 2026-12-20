"""Encrypted backup file, opened by a passphrase instead of this computer's chip.

Layout: magic, 16-byte salt, 12-byte nonce, AES-256-GCM of compressed JSON.
"""
import base64
import datetime as dt
import json
import os
import math
import zlib

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import checkin, quicktest, trial
from .features import FEATURES
from .keys import MIN_PASSPHRASE, SCRYPT, _kek

MAGIC = b"NEURAIWAVE-BACKUP-1\n"
MAX_FILE = 256 << 20
MAX_DATA = 1 << 30


SETTINGS = {"consent": bool, "paused": bool, "popups": bool, "auto_explain": bool, "breaks": bool}


def _num(v, lo=0, hi=4102444800):  # times: 1970 to 2100
    return type(v) in (int, float) and math.isfinite(v) and lo <= v <= hi


def _words(v, most=2000):
    return isinstance(v, str) and len(v) <= most


def _list(v, most=50):
    return isinstance(v, list) and len(v) <= most and all(map(_words, v))


def _typing(r):
    return _num(r["t"]) and bool(quicktest.clean({k: v for k, v in r.items() if k not in ("kind", "t")}))


SHAPES = {
    "settings": lambda r: all(type(r[k]) is t for k, t in SETTINGS.items() if k in r)
    and ("keep_days" not in r or type(r["keep_days"]) is int and 60 <= r["keep_days"] <= 3650)
    and all(_num(r.get(k, 0)) for k in ("since", "backup")) and _words(r.get("contact", ""), 500)
    and _words(r.get("participant", ""), 40)
    and (r.get("emergency", "") == "" or r["emergency"].isascii() and r["emergency"].isdigit()
         and 2 <= len(r["emergency"]) <= 15),
    "window": lambda r: _num(r["t"]) and _words(r["k"], 64) and type(r["n"]) is int and _num(r["n"], 0, 1e6)
    and _num(r.get("d", 0), 0, 86400)
    and (not r["f"] or {"latency", "hold", "fix"} <= r["f"].keys() <= FEATURES.keys()
         and all(_num(v, -1e6, 1e6) for v in r["f"].values())),
    "alert": lambda r: _num(r["t"]) and _num(r["start"]) and (r["answer"] is None or _words(r["answer"], 40))
    and _list(r["signs"]),
    "note": lambda r: _num(r["t"]) and _words(r["text"], 500),
    "explanation": lambda r: _num(r["t"]) and all(map(_words, (
        r["summary"], r["medical_context"], r["source"], r["fallback"], r["level"], r["next_step"])))
    and _list(r["everyday_causes"]) and _list(r["questions_for_doctor"]),
    "tap": lambda r: _num(r["t"]) and all(
        type(r[s][0]) is int and 0 <= r[s][0] <= 250 and _num(r[s][1], 0, 1000) for s in ("left", "right")),
    "typing": _typing,
    "sit": lambda r: _num(r["s"]) and _num(r["e"]) and r["s"] <= r["e"],
    "checkin": lambda r: _num(r["t"]) and bool(checkin.clean(r)),
    "trial": lambda r: _num(r["t"]) and type(r["hour"]) is int and 0 <= r["hour"] <= 23
    and len(r["schedule"]) == trial.DAYS and set(r["schedule"]) <= {0, 1},
    "trialday": lambda r: _num(r["trial"]) and bool(dt.date.fromisoformat(r["day"]))
    and type(r["n"]) is int and 0 <= r["n"] < trial.DAYS and r["arm"] in (0, 1) and _num(r["reminders"], 0, 1000)
    and all(type(r.get(k, 0)) is int and 0 <= r.get(k, 0) <= 10 for k in ("pain", "tired")),
}


def usable(rec):
    """Is this record shaped like one of ours? A bad one could otherwise stop the app from starting."""
    try:
        return bool(SHAPES[rec["kind"]](rec))
    except (KeyError, TypeError, ValueError, AttributeError, IndexError, OverflowError):
        return False


class BackupError(Exception):
    pass


def _cipher(passphrase, salt):
    return AESGCM(_kek(passphrase, dict(SCRYPT, salt=base64.b64encode(salt).decode())))


def write(path, passphrase, records):
    if len(passphrase or "") < MIN_PASSPHRASE:
        raise BackupError(f"Use at least {MIN_PASSPHRASE} characters.")
    salt, nonce = os.urandom(16), os.urandom(12)
    data = zlib.compress(json.dumps(records, separators=(",", ":")).encode())
    tmp = path + ".part"
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(MAGIC + salt + nonce + _cipher(passphrase, salt).encrypt(nonce, data, MAGIC))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except OSError as e:
        raise BackupError(f"The backup was not saved: {e.strerror}") from e


def read(path, passphrase):
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_FILE + 1)
    except OSError as e:
        raise BackupError(f"The file could not be read: {e.strerror}") from e
    n = len(MAGIC)
    if not raw.startswith(MAGIC) or len(raw) < n + 44 or len(raw) > MAX_FILE:
        raise BackupError("That is not a NeurAiWave backup.")
    try:
        packed = _cipher(passphrase or "", raw[n:n + 16]).decrypt(raw[n + 16:n + 28], raw[n + 28:], MAGIC)
    except InvalidTag:
        raise BackupError("Wrong passphrase, or the file is damaged.") from None
    try:
        z = zlib.decompressobj()
        records = json.loads(z.decompress(packed, MAX_DATA))
        ok = not z.unconsumed_tail and isinstance(records, list) and all(
            isinstance(r, dict) and r.get("kind") in SHAPES for r in records)
    except (zlib.error, ValueError, RecursionError, MemoryError):
        ok = False
    if not ok:
        raise BackupError("The backup has content this version does not understand.")
    return records
