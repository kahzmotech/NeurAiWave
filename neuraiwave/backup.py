"""Encrypted backup file, opened by a passphrase instead of this computer's chip.

Layout: magic, 16-byte salt, 12-byte nonce, AES-256-GCM of compressed JSON.
"""
import base64
import json
import os
import zlib

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .keys import MIN_PASSPHRASE, SCRYPT, _kek

MAGIC = b"NEURAIWAVE-BACKUP-1\n"
KINDS = {"window", "alert", "note", "settings", "explanation", "tap", "typing", "sit", "checkin", "trial", "trialday"}
MAX_FILE = 256 << 20
MAX_DATA = 1 << 30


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
            isinstance(r, dict) and r.get("kind") in KINDS for r in records)
    except (zlib.error, ValueError):
        ok = False
    if not ok:
        raise BackupError("The backup has content this version does not understand.")
    return records
