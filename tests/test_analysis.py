import os, random, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from neuraiwave import analysis as A, sim
from neuraiwave.features import IDLE_MS, Windower, measure

END = 1_790_000_000
SEEDS = range(int(os.environ.get("SEEDS", 12)))


def level(days, seed):
    return A.trends(sim.history(days, random.Random(seed), END), END)


class Measuring(unittest.TestCase):
    def test_known_rhythm(self):
        s = [{"k": "k", "p": i * 200.0, "h": 90.0, "c": "s" if i % 6 == 5 else "a",
              "s": "LR"[i % 2], "r": 0, "x": 0} for i in range(120)]
        f = measure(s)
        self.assertEqual((f["hold"], f["gap"], f["latency"], f["speed"], f["asym"]), (90, 110, 200, 300, 0))

    def test_games_and_short_bursts_are_not_measured(self):
        r = random.Random(1)
        self.assertIsNone(measure([dict(s, c="a") for s in sim.strokes(sim.USUAL, r)]))
        self.assertIsNone(measure(sim.strokes(sim.USUAL, r, 30)))

    def test_windows_split_on_idle(self):
        w = Windower()
        for s in sim.strokes(sim.USUAL, random.Random(1), 50):
            self.assertIsNone(w.add(s))
        late = dict(w.strokes[-1], p=w.strokes[-1]["p"] + IDLE_MS + 1)
        self.assertEqual(len(w.add(late)), 50)


class Trends(unittest.TestCase):
    def test_no_conclusions_while_learning(self):
        self.assertEqual(level([sim.MOTOR] * 10, 1)["level"], "learning")
        self.assertEqual(A.trends([], END)["level"], "learning")

    def test_steady_typists_stay_steady(self):
        bad = [s for s in SEEDS if level([sim.USUAL] * 45, s)["level"] != "steady"]
        self.assertLessEqual(len(bad), len(SEEDS) // 12)

    def test_lasting_changes_are_found_and_named(self):
        for person, name in ((sim.MOTOR, "motor"), (sim.COGNITIVE, "cognitive")):
            days = [sim.USUAL] * 20 + [sim.blend(sim.USUAL, person, min(1, i / 20)) for i in range(40)]
            for s in SEEDS:
                t = level(days, s)
                self.assertEqual((t["level"], t["patterns"][0]["id"]), ("doctor", name))

    def test_slow_drift_is_not_absorbed(self):
        days = [sim.blend(sim.USUAL, sim.MOTOR, i / 200) for i in range(200)]
        self.assertEqual(level(days, 3)["level"], "doctor")

    def test_one_bad_week_long_ago_does_not_matter(self):
        days = [sim.USUAL] * 20 + [sim.MOTOR] * 7 + [sim.USUAL] * 25
        self.assertEqual(level(days, 4)["level"], "steady")

    def test_another_keyboard_has_its_own_baseline(self):
        r = random.Random(5)
        old = sim.history([sim.USUAL] * 30, r, END - 5 * 86400, kbd="old")
        new = sim.history([sim.MOTOR] * 5, r, END, kbd="new")
        self.assertNotIn(A.trends(old + new, END)["level"], ("watch", "doctor"))


class Sudden(unittest.TestCase):
    def run_windows(self, person, n, seed, history=20):
        r = random.Random(seed)
        d = A.AcuteDetector(sim.history([sim.USUAL] * history, r, END - 86400))
        for i in range(n):
            if d.add({"t": END + i * 100, "k": "sim", "n": 200, "f": measure(sim.strokes(person, r, 200))}):
                return i + 1
        return 0

    def test_found_by_the_third_window(self):
        self.assertEqual({self.run_windows(sim.ACUTE, 6, s) for s in SEEDS}, {3})

    def test_steady_typing_never_triggers(self):
        self.assertEqual({self.run_windows(sim.USUAL, 150, s) for s in SEEDS}, {0})

    def test_silent_without_enough_history(self):
        self.assertEqual(self.run_windows(sim.ACUTE, 6, 1, history=3), 0)


if __name__ == "__main__":
    unittest.main()
