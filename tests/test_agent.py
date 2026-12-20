import asyncio, json, os, random, subprocess, sys, tempfile, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from neuraiwave import agent as G, keys, sim
from neuraiwave.features import measure


class NoModel:
    def state(self):
        return "no-model"

    def explain(self, *_):
        raise G.ModelError("the model is not installed")


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.sealer, self.popups = keys.MemorySealer(), []
        self.a = self.make()

    def tearDown(self):
        if self.a.store:
            self.a.store.close()

    def make(self):
        return G.Agent(self.d.name, self.d.name, self.sealer, capture=self.d.name + "/cap",
                       notify=lambda: self.popups.append(1), model=NoModel())

    def ask(self, do, **kw):
        return self.a.handle(json.dumps({"do": do, **kw}))

    def history(self, days=20):
        self.a.store.put_many("window", sim.history([sim.USUAL] * days, random.Random(1), time.time() - 86400))
        self.a.acute = G.analysis.AcuteDetector(self.a.windows())
        self.a.trend_cache = None

    def sudden(self, n=3):
        r = random.Random(2)
        for i in range(n):
            self.a.add_window({"t": time.time() - 300 + i * 100, "k": "sim", "n": 200,
                               "f": measure(sim.strokes(sim.ACUTE, r, 200))})


class Life(Base):
    def test_nothing_exists_before_consent(self):
        self.assertEqual(self.ask("status")["state"], "new")
        self.assertFalse(self.a.active())
        self.assertFalse(self.ask("consent", emergency="call mum")["ok"])
        self.assertEqual(os.listdir(self.d.name), [])
        self.assertTrue(self.ask("consent", emergency="112")["ok"])
        self.assertTrue(self.a.active())

    def test_restart_keeps_data_and_passphrase_locks(self):
        self.ask("consent")
        self.ask("note", text="new medicine")
        self.assertTrue(self.ask("passphrase", new="a long passphrase")["ok"])
        self.a.store.close()
        self.a = self.make()
        self.assertEqual(self.ask("status")["state"], "locked")
        for do in ("report", "series", "explain", "note"):
            self.assertFalse(self.ask(do, text="x")["ok"])
        self.assertFalse(self.ask("unlock", passphrase="wrong passphrase")["ok"])
        self.assertTrue(self.ask("unlock", passphrase="a long passphrase")["ok"])
        self.assertEqual(self.ask("status")["notes"][0]["text"], "new medicine")

    def test_delete_everything(self):
        self.ask("consent")
        self.history(2)
        self.assertFalse(self.ask("delete_all")["ok"])
        self.assertTrue(self.ask("delete_all", sure="delete")["ok"])
        self.assertEqual(os.listdir(self.d.name), [])
        self.assertEqual(self.ask("status")["state"], "new")

    def test_bad_requests(self):
        self.ask("consent")
        for line in (b"", b"[]", b"{}", b'{"do":"__init__"}', b'{"do":"answer"}', b"\xff\xfe"):
            self.assertFalse(self.a.handle(line)["ok"], line)
        for v in ({"consent": True}, {"emergency": "9a"}, {"keep_days": 1}, {"popups": "no"}):
            self.assertFalse(self.ask("settings", values=v)["ok"])

    def test_old_data_goes_but_baseline_stays(self):
        self.ask("consent")
        self.history(120)
        self.assertTrue(self.ask("settings", values={"keep_days": 60})["ok"])
        days = {G.analysis.day_of(w["t"]) for w in self.a.windows()}
        self.assertTrue(72 <= len(days) <= 76, len(days))

    def test_number_comes_from_the_time_zone(self):
        for i, (zone, number) in enumerate((("Asia/Kolkata", "112"), ("Europe/London", "999"),
                                            ("America/New_York", "911"), ("Nowhere/X", "112"))):
            link = os.path.join(self.d.name, f"tz{i}")
            os.symlink("/usr/share/zoneinfo/" + zone, link)
            self.assertEqual(G.local_emergency_number(link), number)


class Extras(Base):
    def setUp(self):
        super().setUp()
        self.ask("consent")

    def test_activity_and_day(self):
        self.history(20)
        a = self.ask("activity", days=30)
        total = sum(w["n"] for w in self.a.windows())
        self.assertEqual(sum(n for _, n in a["by_day"]), total)
        self.assertEqual((len(a["grid"]), len(a["grid"][0])), (7, 24))
        day, n = a["by_day"][3]
        d = self.ask("day", day=day)
        self.assertEqual(d["keys"], n)
        self.assertIn("speed", d["measures"])
        for bad in (0, 9999, "7", None, True):
            self.assertFalse(self.ask("activity", days=bad)["ok"], bad)

    def test_activity_with_no_data(self):
        self.assertEqual(len(self.ask("activity", days=7)["by_day"]), 7)

    def test_tags_toggle(self):
        self.ask("tag", text="Alcohol")
        self.assertEqual(list(self.ask("status")["tags"]), ["Alcohol"])
        self.ask("tag", text="Alcohol")
        self.assertEqual(self.ask("status")["tags"], {})
        self.assertFalse(self.ask("tag", text="anything else")["ok"])

    def test_taps(self):
        self.assertTrue(self.ask("tap", left=[50, 20.0], right=[60, 15])["ok"])
        for bad in ([2, 1], [900, 1], ["50", 1], [50], [50, -1], [50, float("nan")]):
            self.assertFalse(self.ask("tap", left=bad, right=[60, 15])["ok"], bad)
        self.assertEqual(len(self.ask("taps")["taps"]), 1)
        self.assertIn("Finger tap test", self.ask("report")["html"])

    def test_typing(self):
        good = {"wpm": 50, "hold": 190, "fix": 5, "errors": 1, "rhythm": .4, "asym": .1}
        before = self.ask("status")["level"]
        self.assertTrue(self.ask("typing", values=good)["judged"]["unusual"])
        self.assertEqual(self.ask("status")["level"], before)
        for bad in (None, [], {}, {**good, "wpm": 900}, {**good, "hold": float("nan")}, {**good, "fix": "x"},
                    {**good, "text": "hello"}):
            self.assertFalse(self.ask("typing", values=bad)["ok"], bad)
        self.assertEqual(len(self.ask("typings")["tests"]), 1)
        html = self.ask("report")["html"]
        self.assertIn("May not be accurate", html)

    def test_backup_moves_to_another_computer(self):
        self.history(5)
        self.ask("note", text="hello-marker")
        path, words = self.d.name + "/b.backup", "a long passphrase"
        self.assertFalse(self.ask("backup", path=path, passphrase="short")["ok"])
        self.assertTrue(self.ask("backup", path=path, passphrase=words)["ok"])
        with open(path, "rb") as f:
            raw = f.read()
        self.assertNotIn(b"hello-marker", raw)
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
        count = len(self.a.windows())
        self.ask("delete_all", sure="delete")
        self.ask("consent")
        for p, w in ((path, "the wrong words"), (self.d.name + "/none", words)):
            self.assertFalse(self.ask("restore", path=p, passphrase=w)["ok"])
        with open(path + "x", "wb") as f:
            f.write(raw[:-1] + bytes([raw[-1] ^ 1]))
        self.assertFalse(self.ask("restore", path=path + "x", passphrase=words)["ok"])
        self.assertEqual(self.a.windows(), [])
        self.assertTrue(self.ask("restore", path=path, passphrase=words)["ok"])
        self.assertEqual(len(self.a.windows()), count)
        self.assertGreater(self.ask("status")["settings"]["backup"], 0)
        self.a.store.close()
        self.a = self.make()
        self.assertEqual((len(self.a.windows()), self.ask("status")["notes"][-1]["text"]), (count, "hello-marker"))


class OldData(Base):
    def test_old_records_of_every_kind_are_deleted(self):
        self.ask("consent", emergency="112")
        from neuraiwave import backup
        self.assertEqual(G.AGES.keys() | {"window", "settings"}, backup.SHAPES.keys())  # a new kind must get an age too
        self.history()
        days = 100
        self.a.store.delete([i for k in G.AGES for i, _ in self.a.store.all(k)])
        for age in (days + 1, days - 1):
            for kind, field in G.AGES.items():
                self.a.store.put(kind, {field: time.time() - age * 86400, "age": age})
        windows = len(self.a.store.all("window"))
        self.assertEqual(self.ask("expiring", keep_days=days)["records"], len(G.AGES))
        self.assertEqual(len(self.a.store.all("note")), 2)  # asking deletes nothing
        self.a.settings["keep_days"] = days
        self.a.apply_retention()
        for kind in G.AGES:
            self.assertEqual([x["age"] for _, x in self.a.store.all(kind)], [days - 1], kind)
        self.assertEqual(len(self.a.store.all("window")), windows)
        self.assertEqual(self.a.settings["emergency"], "112")
        for bad in (1, "60", None, True):
            self.assertFalse(self.ask("expiring", keep_days=bad)["ok"])

    def test_settings_from_an_older_version(self):
        self.ask("consent")
        i, old = self.a.store.all("settings")[0]
        self.a.store.delete([i])
        self.a.store.put("settings", {k: v for k, v in old.items() if k not in ("kind", "backup")})
        self.a.store.close()
        self.a = self.make()
        st = self.ask("status")
        self.assertEqual((st["settings"]["backup"], st["settings"]["consent"]), (0, True))


class Process(unittest.TestCase):
    def test_stops_cleanly(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, NEURAIWAVE_DEMO="1", NEURAIWAVE_RUN=d + "/run", NEURAIWAVE_DATA=d + "/data")
            p = subprocess.Popen([sys.executable, "-I", root + "/run.py", "agent"], env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                self.assertIn(b"ready", p.stdout.readline())
                p.terminate()
                _, err = p.communicate(timeout=10)
                self.assertEqual((p.returncode, err), (0, b""))
                self.assertFalse(os.path.exists(d + "/run/agent.sock"))
            finally:
                p.kill()
                p.communicate()


class Alerts(Base):
    def setUp(self):
        super().setUp()
        self.ask("consent")
        self.history()

    def test_popup_once_then_quiet(self):
        self.sudden()
        s = self.ask("status")
        self.assertEqual((s["level"], len(self.popups)), ("urgent", 1))
        self.sudden()
        self.assertEqual(len(self.popups), 1)
        self.assertTrue(self.ask("answer", id=s["alert"]["id"], answer="no_signs")["ok"])
        self.assertNotEqual(self.ask("status")["level"], "urgent")
        self.sudden()
        self.assertEqual(len(self.popups), 1)

    def test_someone_else_typing_is_left_out_and_does_not_mute(self):
        self.sudden()
        before = len(self.a.windows())
        self.ask("answer", id=self.ask("status")["alert"]["id"], answer="other_person")
        self.assertEqual(sum(1 for w in self.a.windows() if w.get("skip")), 3)
        self.assertEqual(len(self.a.windows()), before)
        self.sudden()
        self.assertEqual(len(self.popups), 2)

    def test_own_check_does_not_hide_a_real_alert(self):
        i = self.ask("checkup")["id"]
        self.assertNotEqual(self.ask("status")["level"], "urgent")
        self.sudden()
        self.assertEqual(len(self.popups), 1)
        self.ask("answer", id=i, answer="closed")
        self.assertEqual(self.ask("status")["level"], "urgent")

    def test_own_check_does_not_mute_later_alerts(self):
        i = self.ask("checkup")["id"]
        self.ask("answer", id=i, answer="no_signs")
        self.sudden()
        self.assertEqual(len(self.popups), 1)

    def test_popups_can_be_turned_off_but_banner_stays(self):
        self.ask("settings", values={"popups": False})
        self.sudden()
        self.assertEqual((len(self.popups), self.ask("status")["level"]), (0, "urgent"))

    def test_report_escapes_notes(self):
        self.ask("note", text="<script>alert(1)</script>")
        self.assertNotIn("<script>", self.ask("report")["html"])


class Stream(Base):
    def test_keystrokes_flow_and_pause_disconnects(self):
        async def go():
            gone = asyncio.Event()

            async def keyboard(r, w):
                w.write(b'{"type":"kbd","id":"k1","name":"Test"}\n')
                base = time.monotonic() * 1000 - 40_000
                for s in sim.strokes(sim.USUAL, random.Random(1), 100, base, "k1"):
                    w.write((json.dumps(s) + "\n").encode())
                await r.read()
                gone.set()
                w.close()
            srv = await asyncio.start_unix_server(keyboard, self.d.name + "/cap")
            self.ask("consent")
            task = asyncio.ensure_future(self.a.capture_loop())
            for _ in range(50):
                await asyncio.sleep(.05)
                if self.ask("status")["today"] >= 100:
                    break
            s = self.ask("status")
            self.assertEqual((s["today"], s["state"]), (100, "running"))
            self.ask("pause", on=True)
            await asyncio.wait_for(gone.wait(), 2)
            self.assertEqual(self.ask("status")["state"], "paused")
            self.assertEqual(len(self.a.windows()), 1)
            task.cancel()
            srv.close()
        asyncio.run(go())

    def explain(self, history):
        async def go():
            self.ask("consent")
            self.a.store.put_many("window", sim.history(history, random.Random(1), time.time()))
            self.a.trend_cache = None
            self.ask("explain")
            e = None
            for _ in range(40):
                await asyncio.sleep(.02)
                e = self.ask("status")["explanation"]
                if e:
                    break
            return e
        return asyncio.run(go())

    def test_explanation_falls_back_and_keeps_the_advice(self):
        e = self.explain([sim.USUAL] * 20 + [sim.MOTOR] * 20)
        self.assertIn("not installed", e["fallback"])
        self.assertIn("doctor's visit", e["next_step"])

    def test_model_is_not_asked_about_a_steady_result(self):
        e = self.explain([sim.USUAL] * 40)
        self.assertEqual((e["level"], e["fallback"], e["everyday_causes"]), ("steady", "", []))


if __name__ == "__main__":
    unittest.main()
