import base64, json, os, sqlite3, subprocess, sys, tempfile, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from neuraiwave import keys, netlock
from neuraiwave.store import Store, WrongKey

PROBE = """
import socket, ctypes, subprocess, threading
def attempt(*a):
    try: socket.socket(*a).close(); return "OPEN"
    except OSError: return "shut"
print(attempt(socket.AF_INET), attempt(socket.AF_INET6), attempt(socket.AF_NETLINK, socket.SOCK_RAW),
      attempt(socket.AF_PACKET, socket.SOCK_RAW), attempt(socket.AF_VSOCK), attempt(socket.AF_BLUETOOTH, socket.SOCK_STREAM, 3))
print(attempt(socket.AF_UNIX))
box = []; t = threading.Thread(target=lambda: box.append(attempt(socket.AF_INET))); t.start(); t.join(); print(box[0])
libc = ctypes.CDLL(None, use_errno=True)
print(libc.syscall(425, 8, ctypes.create_string_buffer(120)))
print(libc.syscall(41 + 0x40000000, 2, 1, 0))
print(subprocess.run([sys.executable, "-c", "import socket; socket.socket()"], capture_output=True).returncode)
"""


class Network(unittest.TestCase):
    def test_every_route_out_is_closed(self):
        p = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {ROOT!r})\n"
                            "from neuraiwave import netlock\nnetlock.engage()\n" + PROBE],
                           capture_output=True, text=True, timeout=30)
        out = p.stdout.splitlines()
        self.assertEqual(out[:1], ["shut shut shut shut shut shut"], p.stderr)
        self.assertEqual(out[1:], ["OPEN", "shut", "-1", "-1", "1"])

    def test_self_check_is_honest_without_the_lock(self):
        self.assertFalse(netlock.is_locked())


class Encryption(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.p = os.path.join(self.d.name, "db")
        self.key = os.urandom(32)

    def fill(self):
        s = Store(self.p, self.key)
        return s, [s.put("window", {"t": 1790000000 + i, "note": "hello-marker"}) for i in range(3)]

    def test_nothing_readable_on_disk(self):
        s, _ = self.fill()
        s.close()
        with open(self.p, "rb") as f:
            raw = f.read()
        for word in (b"window", b"hello-marker", b"1790000000", b"note"):
            self.assertNotIn(word, raw)
        self.assertEqual(os.stat(self.p).st_mode & 0o777, 0o600)

    def test_reopen_and_wrong_key(self):
        s, _ = self.fill()
        s.close()
        again = Store(self.p, self.key)
        self.assertEqual(len(again.all("window")), 3)
        again.close()
        with self.assertRaises(WrongKey):
            Store(self.p, os.urandom(32))

    def test_swapped_and_altered_records_are_rejected(self):
        s, ids = self.fill()
        s.close()
        db = sqlite3.connect(self.p)
        a, b = (db.execute("SELECT blob FROM records WHERE id=?", (i,)).fetchone()[0] for i in ids[:2])
        db.execute("UPDATE records SET blob=? WHERE id=?", (a, ids[1]))
        db.execute("UPDATE records SET blob=? WHERE id=?", (b[:-1] + bytes([b[-1] ^ 1]), ids[2]))
        db.commit()
        db.close()
        s = Store(self.p, self.key)
        self.assertEqual((s.rejected, len(s.all("window"))), (2, 1))
        s.close()

    def test_ids_survive_deletion(self):
        s, ids = self.fill()
        s.delete([ids[0]])
        self.assertEqual(len(s.all("window")), 2)
        self.assertNotIn(s.put("note", {}), ids)
        s.close()


class Keys(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.p = os.path.join(self.d.name, "key.json")

    def test_passphrase(self):
        k = keys.KeyStore(self.p, keys.MemorySealer())
        m = k.create()
        with self.assertRaises(keys.SealError):
            k.change_passphrase(None, "short")
        k.change_passphrase(None, "a long passphrase")
        for bad in (None, "not the passphrase"):
            with self.assertRaises(keys.WrongPassphrase):
                k.open(bad)
        with self.assertRaises(keys.WrongPassphrase):
            k.change_passphrase("wrong one here", None)
        self.assertEqual(k.open("a long passphrase"), m)
        k.change_passphrase("a long passphrase", None)
        self.assertEqual(k.open(), m)

    def test_sealed_by_this_computer(self):
        k = keys.KeyStore(self.p)
        try:
            m = k.create()
        except keys.SealError as e:
            self.skipTest(f"systemd-creds: {e}")
        self.assertEqual(k.open(), m)
        with open(self.p) as f:
            raw = f.read()
        self.assertNotIn(base64.b64encode(m).decode()[:20], raw)
        d = json.loads(raw)
        b = bytearray(base64.b64decode(d["blob"]))
        b[-5] ^= 1
        d["blob"] = base64.b64encode(b).decode()
        with open(self.p, "w") as f:
            json.dump(d, f)
        with self.assertRaises(keys.SealError):
            k.open()


if __name__ == "__main__":
    unittest.main()
