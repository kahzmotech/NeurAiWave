"""Each test here is a bug that was once real, or an attack that must stay harmless."""
import asyncio, contextlib, io, json, os, random, sqlite3, struct, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from neuraiwave import agent as G, backup, capture, trial
from test_agent import Base

RUN = [({"t": 1.0}, {"hold": 9.0})]
NASTY = (None, True, -1, 0, 1, 1e308, float("nan"), float("inf"), 10 ** 30, "", "x", "\0", "<script>", "../../x", "é" * 3000,
         [], [1], {}, {"a": 1}, [[]], "2026-02-31", "delete")


class Hardening(Base):
    def setUp(self):
        super().setUp()
        self.ask("consent", emergency="112")

    def test_an_alert_nobody_answered_does_not_silence_the_next(self):
        self.a.raise_alert(RUN)
        self.a.raise_alert(RUN)
        self.assertEqual(len(self.popups), 1)
        i, old = self.a.alerts()[0]
        self.a.store.put("alert", {**{k: v for k, v in old.items() if k != "kind"}, "t": time.time() - 2 * 3600}, i)
        self.a.raise_alert(RUN)
        self.assertEqual(len(self.popups), 2)
        self.assertEqual([a["answer"] for _, a in self.a.alerts()], ["missed", None])
        self.assertNotEqual(self.ask("status")["alert"]["id"], i)

    def test_a_full_disk_is_reported_and_recording_goes_on(self):
        real, put = asyncio.sleep, self.a.store.put

        def full(*_):
            raise sqlite3.OperationalError("database or disk is full")

        async def go():
            with mock.patch.object(G.asyncio, "sleep", lambda _: real(0)), contextlib.redirect_stderr(io.StringIO()):
                self.a.flush_windows = full
                task = asyncio.ensure_future(self.a.tick())
                for _ in range(10):
                    await real(0)
                self.assertFalse(task.done())
                task.cancel()
        asyncio.run(go())
        self.assertIn("disk", self.ask("status")["trouble"])
        with mock.patch.object(self.a.store, "put", full):
            self.assertIn("could not be", self.ask("note", text="x")["error"])
        self.a.store.put = put
        self.a.add_window({"t": time.time(), "k": "k", "n": 3, "f": None})
        self.assertEqual(self.ask("status")["trouble"], "")

    def test_damaged_files_are_explained_not_fatal(self):
        self.a.store.close()
        for name, junk in (("records.db", b"garbage" * 300), ("key.json", b"{")):
            with open(os.path.join(self.d.name, name), "r+b") as f:
                f.truncate()
                f.write(junk)
            self.a = self.make()
            s = self.ask("status")
            self.assertEqual(s["state"], "error")
            self.assertIn("damaged", s["error"])
            self.assertFalse(self.ask("note", text="x")["ok"])

    def test_bad_records_in_a_backup_are_left_out(self):
        now = time.time()
        good = {"kind": "note", "t": now, "text": "kept"}
        bad = [{"kind": "tap", "t": now, "left": ["<script>x</script>", 1], "right": [50, 1]},
               {"kind": "settings", "keep_days": "many"}, {"kind": "settings", "emergency": "call mum"},
               {"kind": "window", "t": float("nan"), "k": "k", "n": 1, "f": None},
               {"kind": "window", "t": now, "k": "k", "n": 1, "f": {"hold": "x"}}, {"kind": "note"},
               {"kind": "trialday", "trial": now, "day": "../x", "n": 0, "arm": 0, "reminders": 0}]
        path = self.d.name + "/b"
        backup.write(path, "a long passphrase", [good, *bad])
        r = self.ask("restore", path=path, passphrase="a long passphrase")
        self.assertEqual((r["records"], r["skipped"]), (1, len(bad)))
        self.a.store.close()
        self.a = self.make()
        self.assertEqual(self.ask("status")["notes"][0]["text"], "kept")
        self.assertTrue(self.ask("report")["ok"])
        backup.write(path, "a long passphrase", bad)
        self.assertFalse(self.ask("restore", path=path, passphrase="a long passphrase")["ok"])
        self.assertEqual(self.ask("status")["notes"][0]["text"], "kept")

    def test_everything_the_app_writes_can_be_restored(self):
        self.a.store.close()
        for n in os.listdir(self.d.name):
            os.unlink(os.path.join(self.d.name, n))
        self.a = self.make()
        self.a.demo = True
        G.load_demo(self.a)
        self.a.do_demo_sudden({})
        self.a.store.put("trial", {"t": time.time(), "hour": 18, "schedule": trial.schedule()})
        asyncio.run(self.a.explain())
        kinds = {r["kind"] for r in self.a.store.records.values()}
        self.assertEqual(kinds, set(backup.SHAPES))
        self.assertEqual([r for r in self.a.store.records.values() if not backup.usable(r)], [])

    def test_report_cannot_load_or_run_anything(self):
        self.assertIn("default-src 'none'", self.ask("report")["html"])

    def test_random_requests_never_break_the_agent(self):
        rng = random.Random(5)
        fields = ("text", "id", "day", "days", "hour", "pain", "tired", "values", "answer", "signs", "left", "right", "on",
                  "answers", "flags", "role", "age", "hours", "agree", "path", "old", "new", "sure", "passphrase", "emergency")
        does = [n[3:] for n in dir(self.a) if n.startswith("do_") and n not in ("do_passphrase", "do_lock", "do_delete_all")]
        with mock.patch.object(self.a, "start_explaining"), mock.patch.object(backup, "write"):
            for _ in range(4000):
                q = {f: rng.choice(NASTY) for f in rng.sample(fields, 8)}
                r = self.a.handle(json.dumps({"do": rng.choice(does), **q}))
                self.assertIn(r["ok"], (True, False))
                json.dumps(r)
            for line in (b"", b"[]", b"null", b"{", b"\xff", b'{"do":[]}', b"[" * 100000):
                self.assertFalse(self.a.handle(line)["ok"])
        self.a.store.close()
        self.a = self.make()
        self.assertTrue(self.ask("status")["ok"])
        self.assertTrue(self.ask("report")["ok"])

    def test_random_changes_to_a_backup_never_stop_the_app(self):
        self.history(16)
        self.ask("tap", left=[50, 10], right=[50, 10])
        self.ask("typing", values={"wpm": 50, "hold": 100, "fix": 3, "errors": 1, "rhythm": .5})
        base = [r for r in self.a.store.records.values() if r["kind"] != "window"] + self.a.windows()[-40:]
        rng = random.Random(7)
        for _ in range(60):
            records = json.loads(json.dumps(base))
            for r in rng.sample(records, 8):
                k = rng.choice([k for k in r if k != "kind"])
                r[k] = rng.choice(NASTY)
            with mock.patch.object(backup, "read", return_value=records):
                self.ask("restore", path=self.d.name, passphrase="x")
            for do in ("status", "report", "series", "strain", "taps", "typings", "trial"):
                self.assertTrue(self.ask(do)["ok"], do)
            self.a.store.close()
            self.a = self.make()
            self.assertEqual(self.a.error, "")


class Keyboard(unittest.TestCase):
    def test_random_events_never_break_the_service(self):
        rng = random.Random(3)
        with tempfile.TemporaryDirectory() as d:
            srv = capture.Server(d + "/s", os.getuid(), d, whoami=os.getuid)
            r, w = os.pipe()
            os.set_blocking(r, False)
            srv.add_device(d + "/event0", r, "k", "K")
            for _ in range(2000):
                os.write(w, struct.pack("llHHi", rng.randrange(1 << 40), rng.randrange(1 << 20), rng.choice((0, 1, 1, 4)),
                                        rng.randrange(768), rng.choice((0, 1, 2, -1, 1 << 30))))
                srv.read(d + "/event0")
            self.assertLess(len(srv.devices[d + "/event0"][3].down), 769)
            os.close(w)
            srv.read(d + "/event0")
            srv.listener.close()

    def test_nobody_can_listen_along(self):
        import socket
        with tempfile.TemporaryDirectory() as d:
            srv = capture.Server(d + "/s", os.getuid(), d, whoami=os.getuid)
            clients = []
            for _ in range(2):
                c = socket.socket(socket.AF_UNIX)
                c.connect(d + "/s")
                c.settimeout(1)
                srv.step(.1)
                clients.append(c)
            self.assertEqual(clients[1].recv(10), b"")
            self.assertEqual(len(srv.clients), 1)
            clients[0].close()
            srv.step(.1)
            again = socket.socket(socket.AF_UNIX)
            again.connect(d + "/s")
            srv.step(.1)
            self.assertEqual(len(srv.clients), 1)
            for c in (clients[1], again):
                c.close()
            srv.listener.close()


if __name__ == "__main__":
    unittest.main()
