import os, sys, time, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_agent import Base  # noqa: E402
from test_strain import answers  # noqa: E402
from neuraiwave import trial as T  # noqa: E402

NOON = time.mktime((2026, 11, 2, 12, 0, 0, 0, 0, -1))
DAY = 86400


def table(on, off, order=(1, 0) * 7):
    a, b = iter(on), iter(off)
    return [{"n": n, "arm": x, "pain": next(a if x else b), "tired": None, "drift": None, "longest": None}
            for n, x in enumerate(order)]


class Design(unittest.TestCase):
    def test_schedule_is_balanced_and_random(self):
        many = [T.schedule() for _ in range(200)]
        for s in many:
            self.assertEqual(len(s), 14)
            self.assertTrue(all(s[i] + s[i + 1] == 1 for i in range(0, 14, 2)))
        first = [s[0] for s in many]
        self.assertTrue(60 < sum(first) < 140)
        self.assertGreater(len(set(map(tuple, many))), 60)

    def test_late_evening_belongs_to_the_same_day(self):
        self.assertEqual(T.day_key(NOON), T.day_key(NOON + 14 * 3600))
        self.assertNotEqual(T.day_key(NOON), T.day_key(NOON + 17 * 3600))

    def test_exact_p(self):
        r = T.compare(table([2] * 7, [5] * 7), "pain")
        self.assertEqual((r["diff"], r["p"]), (-3, round(2 / 128, 3)))
        self.assertEqual(T.compare(table([4] * 7, [4] * 7), "pain")["p"], 1)

    def test_verdicts(self):
        title = lambda on, off: T.result(table(on, off))["title"]
        self.assertIn("better", title([2] * 7, [5] * 7))
        self.assertIn("worse", title([6] * 7, [3] * 7))
        self.assertIn("No clear", title([3, 5, 4, 6, 2, 5, 4], [4, 4, 5, 5, 3, 4, 5]))
        self.assertIn("Not enough", title([2] * 4 + [None] * 3, [5] * 7))

    def test_drift_does_not_need_long_sittings(self):
        f = lambda lat: {"latency": lat, "hold": 100, "fix": 3}
        sits = [{"s": i * 3600, "e": i * 3600 + 2400, "w": [{"t": i * 3600 + m, "k": "a", "f": f(200 + 10 * i)}
                                                           for m in (300, 900, 1500, 2100)]} for i in range(5)]
        self.assertGreater(T.drift(sits), 10)
        self.assertIsNone(T.drift(sits[:1]))
        self.assertIsNone(T.drift([]))


class Running(Base):
    def setUp(self):
        super().setUp()
        self.ask("consent")
        self.sent = []
        self.a.note = lambda title, body: self.sent.append(title)
        self.clock = mock.patch("neuraiwave.agent.time.time", lambda: self.now)
        self.now = NOON
        self.clock.start()
        self.addCleanup(self.clock.stop)

    def work(self, start, minutes):
        for m in range(minutes + 1):
            self.now = start + m * 60
            self.a.seen_active(self.now)

    def test_whole_experiment(self):
        self.assertEqual(self.ask("trial")["state"], "none")
        self.assertFalse(self.ask("trial_start", hour=3)["ok"])
        self.assertTrue(self.ask("trial_start", hour=18)["ok"])
        self.assertFalse(self.ask("trial_start", hour=18)["ok"])
        self.work(NOON, 100)
        self.assertEqual((self.ask("trial")["done"], self.sent), (0, []))  # not on the first, partial day
        self.assertFalse(self.ask("trial_rate", pain=1, tired=1)["ok"])
        plan = self.a.store.all("trial")[-1][1]["schedule"]
        for n in range(14):
            self.sent.clear()
            self.work(NOON + (n + 1) * DAY, 70)
            self.assertEqual(self.sent.count("Time for a short break"), 2 * plan[n])  # at 45 and 65 minutes
            r = self.ask("trial")
            self.assertEqual((r["state"], r["done"], r["pain"]), ("running", n + 1, None))
            self.assertFalse({"arm", "result", "schedule"} & set(r))  # nothing leaks
            self.work(NOON + (n + 1) * DAY + 6.5 * 3600, 10)
            self.assertEqual(self.sent.count("How did today feel?"), 1)
            for bad in (11, -1, "3", None, True):
                self.assertFalse(self.ask("trial_rate", pain=bad, tired=2)["ok"], bad)
            self.assertTrue(self.ask("trial_rate", pain=3 if plan[n] else 6, tired=5)["ok"])
        self.ask("checkin", **answers())
        self.assertEqual(len(self.ask("research", agree=True)["files"]["trialdays.csv"].splitlines()), 1)
        self.now += DAY
        r = self.ask("trial")
        self.assertEqual(r["state"], "finished")
        self.assertIn("better", r["result"]["title"])
        self.assertEqual(r["result"]["outcomes"]["longest"]["on"], 70)
        self.assertIn("about as long", r["result"]["followed"])
        rows = self.ask("research", agree=True)["files"]["trialdays.csv"].splitlines()
        self.assertEqual((len(rows), len({x.count(",") for x in rows})), (15, 1))
        self.assertNotIn("2026-", "".join(rows))
        self.assertIn("Break experiment", self.ask("report")["html"])
        self.work(self.now, 60)
        self.assertEqual(self.ask("trial")["done"], 14)

    def test_breaks_reset_the_clock(self):
        self.ask("trial_start", hour=23)
        i, t = self.a.store.all("trial")[-1]
        self.a.store.put("trial", {**t, "schedule": [1, 0] * 7}, i)
        self.work(NOON + DAY, 40)
        self.work(NOON + DAY + 46 * 60, 40)
        self.assertEqual(self.sent, [])
        self.assertEqual(self.ask("trial")["done"], 1)

    def test_reminders_can_be_kept_but_never_mix_with_an_experiment(self):
        self.work(NOON, 50)
        self.assertEqual(self.sent, [])
        self.assertTrue(self.ask("settings", values={"breaks": True})["ok"])
        self.work(NOON + 3 * 3600, 50)
        self.assertEqual(self.sent, ["Time for a short break"])
        self.ask("trial_start", hour=23)
        i, t = self.a.store.all("trial")[-1]
        self.a.store.put("trial", {**t, "schedule": [0, 1] * 7}, i)
        self.work(NOON + DAY, 70)
        self.assertEqual(len(self.sent), 1)

    def test_old_experiments_are_deleted(self):
        self.ask("trial_start", hour=18)
        self.work(NOON + DAY, 5)
        self.now += 100 * DAY
        self.ask("settings", values={"keep_days": 60})
        self.assertEqual((self.a.store.all("trial"), self.a.store.all("trialday")), ([], []))

    def test_stop_and_time_limit(self):
        self.ask("trial_start", hour=18)
        self.ask("trial_stop")
        self.assertEqual(self.ask("trial")["state"], "stopped")
        self.ask("trial_start", hour=18)
        self.now += 50 * DAY
        r = self.ask("trial")
        self.assertEqual((r["state"], r["result"]["title"]), ("finished", "Not enough ratings"))

    def test_keyboard_is_used_when_the_desktop_gives_no_idle_time(self):
        self.assertIsNone(self.a.last_input(None))
        self.a.live.append(time.monotonic() * 1000)
        self.assertAlmostEqual(self.a.last_input(None), self.now, delta=2)
        self.assertIsNone(self.a.last_input(500))
