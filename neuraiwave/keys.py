"""The master key: random, sealed to this computer, optional passphrase on top."""
import base64
import json
import os
import subprocess

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

# First 16 bytes of a systemd credential sealed for one user with the TPM as well as the system's own key
WITH_TPM = bytes.fromhex("ef4ac13679a9480ea7db68897f9f165d")
SCRYPT = {"n": 2 ** 17, "r": 8, "p": 1}
MIN_PASSPHRASE = 10


class SealError(Exception):
    """The key could not be sealed or opened. The message is for the user."""


class WrongPassphrase(SealError):
    pass


class MachineSealer:
    """systemd-creds: uses the TPM chip when there is one, bound to this user."""

    def _run(self, args, data):
        try:
            p = subprocess.run(["systemd-creds", *args, "--user", "--name=neuraiwave", "-", "-"],
                               input=data, capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise SealError(f"systemd-creds is not usable: {e}") from e
        if p.returncode:
            raise SealError(p.stderr.decode(errors="replace").strip() or "systemd-creds failed")
        return p.stdout

    def seal(self, data):
        """For one user, systemd picks the key itself and ignores --with-key. So read what it
        really used from the result, and never claim a TPM that was not involved."""
        blob = self._run(["encrypt"], data)
        return self.kind(blob), blob

    @staticmethod
    def kind(blob):
        try:
            return "tpm2" if base64.b64decode(blob)[:16] == WITH_TPM else "host"
        except ValueError:
            return "host"

    def unseal(self, blob):
        return self._run(["decrypt"], blob)

    def usable(self):
        """Can this system seal a key at all? Needs systemd 256 or newer."""
        try:
            return self.unseal(self.seal(b"test")[1]) == b"test"
        except SealError:
            return False


class MemorySealer:
    """No protection. For demo mode and tests, which hold invented data only."""

    def seal(self, data):
        return "demo", data

    def unseal(self, blob):
        return blob

    def usable(self):
        return True


def _kek(passphrase, p):
    return Scrypt(salt=base64.b64decode(p["salt"]), length=32,
                  n=p["n"], r=p["r"], p=p["p"]).derive(passphrase.encode())


class KeyStore:
    def __init__(self, path, sealer=None):
        self.path = path
        self.sealer = sealer or MachineSealer()
        self.sealable = None  # not tried yet

    def exists(self):
        return os.path.exists(self.path)

    def info(self):
        with open(self.path) as f:
            d = json.load(f)
        seal = d["seal"]
        if seal in ("tpm2", "host"):  # version 0.1 could write "tpm2" on computers without one
            seal = MachineSealer.kind(base64.b64decode(d["blob"]))
        return {"seal": seal, "passphrase": bool(d["pass"])}

    def can_seal(self):
        if self.sealable is None:
            self.sealable = self.sealer.usable()
        return self.sealable

    def create(self, passphrase=None):
        master = os.urandom(32)
        self._write(master, passphrase, self.can_seal())
        return master

    def _write(self, master, passphrase, seal_it):
        """seal_it False: this system cannot seal, so the passphrase is the only protection."""
        if not seal_it and not passphrase:
            raise SealError("This system cannot seal the key to the computer, so a passphrase is needed.")
        params, inner = None, master
        if passphrase:
            if len(passphrase) < MIN_PASSPHRASE:
                raise SealError(f"Use at least {MIN_PASSPHRASE} characters.")
            params = dict(SCRYPT, salt=base64.b64encode(os.urandom(16)).decode())
            nonce = os.urandom(12)
            inner = nonce + AESGCM(_kek(passphrase, params)).encrypt(nonce, master, b"naw-master")
        seal, blob = self.sealer.seal(inner) if seal_it else ("none", inner)
        if seal_it and self.sealer.unseal(blob) != inner:  # never keep a key we cannot reopen
            raise SealError("The sealed key could not be read back.")
        tmp = self.path + ".new"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({"v": 1, "seal": seal, "pass": params,
                       "blob": base64.b64encode(blob).decode()}, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)
        folder = os.open(os.path.dirname(self.path) or ".", os.O_RDONLY)
        try:  # so a power cut cannot bring the old key file back
            os.fsync(folder)
        finally:
            os.close(folder)

    def open(self, passphrase=None):
        with open(self.path) as f:
            d = json.load(f)
        inner = base64.b64decode(d["blob"])
        if d["seal"] != "none":
            inner = self.sealer.unseal(inner)
        if not d["pass"]:
            return inner
        if not passphrase:
            raise WrongPassphrase("A passphrase is needed.")
        try:
            return AESGCM(_kek(passphrase, d["pass"])).decrypt(inner[:12], inner[12:], b"naw-master")
        except InvalidTag:
            raise WrongPassphrase("That passphrase is not right.") from None

    def change_passphrase(self, old, new):
        # A sealed key stays sealed: if sealing fails now, this raises and the old key is kept
        self._write(self.open(old), new or None, self.info()["seal"] != "none")
