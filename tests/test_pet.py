import json, os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from neuraiwave import agent as G, pet
from neuraiwave.ui import petart
from test_agent import Base

CALM = {**pet.DEFAULTS, "state": "running", "trouble": "", "idle": 10, "rate": 0, "explaining": False, "alert": False,
        "missed": False, "break": False, "unread": False, "today": 1200, "number": "112", "demo": False}


class Art(unittest.TestCase):
    def test_every_frame_draws_and_every_scene_moves(self):
        for name, (count, wait) in petart.SCENES.items():
            frames = [petart.draw(name, i) for i in range(count)]
            self.assertTrue(all(len(f) == petart.W * petart.H * 4 for f in frames), name)
            self.assertTrue(all(sum(f[3::4]) > 60 * 255 for f in frames), name)
            self.assertGreater(len(set(frames)), 1, name)
            self.assertEqual({a for f in frames for a in f[3::4]}, {0, 255}, name)  # hard pixels only
            self.assertGreaterEqual(wait, 100)

    def test_nothing_flashes_faster_than_three_times_a_second(self):
        """Faster red flashes can trigger seizures."""
        count, wait = petart.SCENES["emergency"]
        at = 4 * (7 * petart.W + 11)  # the spark on the antenna, which keeps its place in this part
        dots = [petart.draw("emergency", i)[at:at + 4] for i in range(8, 28)]
        self.assertEqual(set(dots), {petart.RGBA["r"], petart.RGBA["R"]})
        changes = sum(a != b for a, b in zip(dots, dots[1:]))
        self.assertLess(changes / 2 / ((len(dots) - 1) * wait / 1000), 3)


class Window(unittest.TestCase):
    def test_window_code_loads_with_this_gtk(self):
        import subprocess
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        p = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); from neuraiwave.ui import petwindow; "
                            "petwindow.Gtk.Snapshot.append_scaled_texture", root], capture_output=True, text=True,
                           env={k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")})
        self.assertEqual(p.returncode, 0, p.stderr)


class Choice(unittest.TestCase):
    def scene(self, **kw):
        name, text, show = pet.scene({**CALM, **kw})
        self.assertIn(name, petart.SCENES)
        return name, text, show

    def test_what_it_does(self):
        for kw, want in (({"idle": 0.5}, "type"), ({"idle": 20}, "watch"), ({"idle": 200}, "relax"), ({"idle": 900}, "sleep"),
                         ({"state": "paused"}, "paused"), ({"state": "locked"}, "locked"), ({"state": "no-capture"}, "problem"),
                         ({"state": "error"}, "problem"), ({"trouble": "x", "idle": 0}, "problem"), ({"break": True, "idle": 0}, "stretch"),
                         ({"explaining": True}, "think"), ({"unread": True}, "message"), ({"unread": True, "idle": 0}, "type"),
                         ({"missed": True}, "message")):
            self.assertEqual(self.scene(**kw)[0], want, kw)
        self.assertEqual(pet.scene(None)[0], "problem")

    def test_emergency_beats_everything_and_never_pretends_to_call(self):
        name, text, show = self.scene(alert=True, state="paused", trouble="x", idle=0, **{"break": True})
        self.assertEqual((name, show), ("emergency", "always"))
        self.assertIn("Call 112 yourself", text)

    def test_results_are_never_shown_on_the_screen(self):
        for kw in ({"unread": True}, {"missed": True}, {"explaining": True}, {"idle": 400}):
            text = self.scene(**kw)[1].lower()
            for word in ("parkinson", "memory", "doctor", "disease", "stroke", "health"):
                self.assertNotIn(word, text)

    def test_pace(self):
        self.assertLess(pet.pace(140, 60), 140)
        self.assertGreater(pet.pace(140, 2), 140)
        self.assertGreaterEqual(pet.pace(140, 10 ** 6), 90)


class InAgent(Base):
    def test_before_consent_and_while_locked(self):
        self.assertEqual(self.ask("pet")["state"], "new")
        self.assertTrue(self.ask("pet_set", values={"on": False})["ok"])
        self.assertEqual(os.listdir(self.d.name), [])
        self.ask("consent", emergency="112")
        self.ask("pet_set", values={"on": True, "size": 4, "x": -20, "y": 7})
        self.ask("passphrase", new="a long passphrase")
        self.a.store.close()
        self.a = self.make()
        p = self.ask("pet")
        self.assertEqual((p["state"], p["size"], p["x"], p["today"], p["number"]), ("locked", 4, -20, 0, ""))
        self.ask("delete_all", sure="delete")
        self.assertEqual(os.listdir(self.d.name), [])

    def test_bad_settings(self):
        self.ask("consent")
        for v in ({"on": 1}, {"size": 99}, {"size": True}, {"x": "0"}, {"y": 10 ** 9}, {"z": 1}, [], None):
            self.assertFalse(self.ask("pet_set", values=v)["ok"], v)
        for junk in ("", "[]", '{"size": 99, "on": "no", "x": 5}'):
            with open(self.a.pet_path, "w") as f:
                f.write(junk)
            self.assertEqual({**pet.load(self.a.pet_path), "x": None}, pet.DEFAULTS)

    def test_typing_alert_and_letter(self):
        self.ask("consent", emergency="112")
        self.a.last_key -= 100
        self.assertGreater(self.ask("pet")["idle"], 90)
        self.a.stroke({"k": "k", "p": time.monotonic() * 1000, "h": 90, "c": "a", "s": "L", "r": 0, "x": 0})
        p = self.ask("pet")
        self.assertLess(p["idle"], 2)
        self.assertEqual((p["rate"], p["today"]), (1, 1))
        self.a.raise_alert([({"t": time.time()}, {"hold": 9.0})])
        self.assertTrue(self.ask("pet")["alert"])
        i, a = self.a.alerts()[0]
        self.a.store.put("alert", {**{k: v for k, v in a.items() if k != "kind"}, "t": time.time() - 7200}, i)
        p = self.ask("pet")
        self.assertEqual((p["alert"], p["missed"]), (False, True))
        with mock.patch.object(self.a, "trend", return_value={"level": "doctor"}):
            self.assertTrue(self.ask("pet")["unread"])
            self.assertTrue(self.ask("seen")["ok"])
            self.assertFalse(self.ask("pet")["unread"])

    def test_started_only_when_wanted_and_not_again_and_again(self):
        self.ask("consent")
        made = []

        class Proc:
            code = None

            def poll(self):
                return self.code

        def popen(*_a, **_k):
            made.append(Proc())
            return made[-1]
        with mock.patch.object(G.subprocess, "Popen", popen), mock.patch.dict(os.environ, {"DISPLAY": ":9"}):
            self.a.pet_step()
            self.assertEqual(len(made), 0)  # only a running agent starts it
            self.a.serving = True
            for _ in range(3):
                self.a.pet_step()
            self.assertEqual(len(made), 1)
            for _ in range(10):
                made[-1].code = 1
                self.a.pet_step()
            self.assertEqual(len(made), 3)  # gives up
            self.ask("pet_set", values={"on": False})
            self.assertEqual(len(made), 3)
            self.ask("pet_set", values={"on": True})
            self.assertEqual(len(made), 4)
            self.a.pet_proc, n = None, len(made)
            with mock.patch.dict(os.environ, {"DISPLAY": "", "WAYLAND_DISPLAY": ""}):
                self.a.pet_step()
            self.assertEqual(len(made), n)


if __name__ == "__main__":
    unittest.main()
