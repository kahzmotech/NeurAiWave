"""Encrypted record store. Everything, timestamps included, is AES-256-GCM."""
import json
import os
import sqlite3

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


class WrongKey(Exception):
    pass


class Store:
    def __init__(self, path, master):
        self.path = path
        if not os.path.exists(path):
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600))
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.execute("PRAGMA journal_mode=DELETE")
        self.db.execute("CREATE TABLE IF NOT EXISTS meta(salt BLOB, probe BLOB)")
        self.db.execute("CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY, blob BLOB)")
        row = self.db.execute("SELECT salt, probe FROM meta").fetchone()
        self.salt = row[0] if row else os.urandom(32)
        self.aes = AESGCM(HKDF(hashes.SHA256(), 32, self.salt, b"neuraiwave records v1").derive(master))
        if row:
            try:
                self._open(0, row[1])
            except InvalidTag:
                raise WrongKey("This data was encrypted with a different key.") from None
        else:
            self.db.execute("INSERT INTO meta VALUES(?,?)", (self.salt, self._seal(0, b"ok")))
        self.rejected = 0
        self.records, self.kinds = {}, {}
        for rid, blob in self.db.execute("SELECT id, blob FROM records ORDER BY id"):
            try:
                self._index(rid, json.loads(self._open(rid, blob)))
            except (InvalidTag, ValueError):
                self.rejected += 1  # altered or damaged: never trusted
        top = self.db.execute("SELECT MAX(id) FROM records").fetchone()[0]
        self.next_id = (top or 0) + 1

    def _index(self, rid, rec):
        self.records[rid] = rec
        self.kinds.setdefault(rec["kind"], {})[rid] = rec

    def _aad(self, rid):
        return self.salt + rid.to_bytes(8, "big")  # ties a record to its place

    def _seal(self, rid, data):
        nonce = os.urandom(12)
        return nonce + self.aes.encrypt(nonce, data, self._aad(rid))

    def _open(self, rid, blob):
        return self.aes.decrypt(blob[:12], blob[12:], self._aad(rid))

    def put(self, kind, value, rid=None):
        if rid is None:
            rid = self.next_id
            self.next_id += 1
        rec = {"kind": kind, **value}
        blob = self._seal(rid, json.dumps(rec, separators=(",", ":")).encode())
        self.db.execute("INSERT OR REPLACE INTO records VALUES(?,?)", (rid, blob))
        self._index(rid, rec)
        return rid

    def put_many(self, kind, values):
        self.db.execute("BEGIN")
        try:
            for v in values:
                self.put(kind, v)
        finally:
            self.db.execute("COMMIT")

    def delete(self, rids):
        rids = list(rids)
        self.db.executemany("DELETE FROM records WHERE id=?", [(r,) for r in rids])
        for r in rids:
            rec = self.records.pop(r, None)
            if rec:
                del self.kinds[rec["kind"]][r]

    def all(self, kind):
        return list(self.kinds.get(kind, {}).items())

    def one(self, kind, default):
        rows = self.all(kind)
        return {**default, **{k: v for k, v in rows[-1][1].items() if k != "kind"}} if rows else dict(default)

    def set_one(self, kind, value):
        rows = self.all(kind)
        self.put(kind, value, rows[-1][0] if rows else None)

    def replace_all(self, records):
        """Swap in records from a backup, all or nothing."""
        before = self.records, self.kinds
        self.db.execute("BEGIN")
        try:
            self.db.execute("DELETE FROM records")
            self.records, self.kinds = {}, {}
            for rec in records:
                self.put(rec["kind"], {k: v for k, v in rec.items() if k != "kind"})
        except BaseException:
            self.db.execute("ROLLBACK")
            self.records, self.kinds = before
            raise
        self.db.execute("COMMIT")

    def size(self):
        return os.path.getsize(self.path)

    def close(self):
        self.db.close()
        self.records, self.kinds = {}, {}
