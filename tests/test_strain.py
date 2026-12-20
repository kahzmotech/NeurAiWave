import os, random, sys, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_agent import Base  # noqa: E402
from neuraiwave import checkin as C, sim, strain as S  # noqa: E402

NOW = 1_790_000_000
NONE = {"habits": None, "wear": {"worn": []}}


def answers(flags=(), role="developer", age="30 to 44", **kw):
    return {"role": role, "age": age, "hours": "4 to 8 hours", "answers": {**dict.fromkeys(C.IDS, 0), **kw},
            "flags": list(flags)}


def ids(**kw):
    return [f["id"] for f in C.judge(answers(**kw), NONE)["found"]]


class Sittings(unittest.TestCase):
    def test_gaps(self):
        w = [{"t": NOW + t, "d": 60, "k": "a", "f": None} for t in (60, 300, 800)]
        self.assertEqual([(x["s"] - NOW, x["e"] - NOW) for x in S.sittings(w)], [(0, 300), (740, 800)])
        # mouse use in between joins them
        self.assertEqual(len(S.sittings(w, [{"s": NOW + 250, "e": NOW + 790}])), 1)

    def test_wear_found_only_when_real(self):
        for worn, person in ((True, None), (False, 0)):
            rng = random.Random(4)
            windows, sits = sim.desk_days(sim.USUAL, rng, NOW)
            if not worn:  # same sittings, but typing that does not change
                windows = [{**w, "f": sim.history([sim.USUAL], rng, NOW, (1, 1))[0]["f"]} for w in windows[:200]]
            r = S.analyse(windows, sits, NOW)["wear"]
            self.assertTrue(r["ready"])
            self.assertEqual("latency" in r["worn"], worn, r)

    def test_no_data(self):
        r = S.analyse([], [], NOW)
        self.assertEqual((r["habits"], r["wear"]["ready"]), (None, False))

    def test_habits(self):
        t = time.mktime((2026, 12, 10, 23, 0, 0, 0, 0, -1))
        h = S.habits(S.sittings([], [{"s": t, "e": t + 7200}]), t + 86400)
        self.assertEqual((h["longest"], h["nights"], h["hours"]), (120, 1, 2.0))


class Check(unittest.TestCase):
    def test_patterns(self):
        self.assertEqual(ids(), [])
        self.assertEqual(ids(thumb_tingle=2, night_hand=1), ["carpal"])
        self.assertEqual(ids(little_tingle=2), ["ulnar"])
        self.assertEqual(ids(weak_grip=3), [])  # weak grip alone fits too many things
        self.assertEqual(ids(dry_eyes=2, blur=1), ["eyes"])
        self.assertEqual(ids(low_back=3, back_leg=1), ["back"])

    def test_red_flags_come_first(self):
        j = C.judge(answers(flags=["back", "leg"], neck=3), NONE, "112")
        self.assertEqual(j["level"], "now")
        self.assertIn("112", j["step"])
        self.assertEqual(C.judge(answers(flags=["leg"]), NONE)["level"], "soon")

    def test_every_rule_can_fire_and_has_advice(self):
        for key, (_, _, qs, some, several, tip, doctor) in C.RULES.items():
            self.assertTrue(set(qs) <= set(C.IDS))
            self.assertTrue(some <= several <= 3 * len(qs) and tip and "doctor" in doctor.lower() or key == "eyes")
            self.assertIn(key, ids(**dict.fromkeys(qs, 3)))

    def test_measurements_never_create_a_finding(self):
        facts = {"habits": {"days": 14, "longest": 300, "nights": 14}, "wear": {"worn": ["latency"]}}
        j = C.judge(answers(), facts)
        self.assertEqual((j["level"], j["found"], len(j["measured"])), ("none", [], 3))

    def test_never_says_you_have(self):
        j = str(C.judge(answers(**dict.fromkeys(C.IDS, 3)), NONE)).lower()
        self.assertNotIn("you have ", j)


class InAgent(Base):
    def setUp(self):
        super().setUp()
        self.ask("consent")

    def test_check_is_stored_and_validated(self):
        good = answers(neck=2)
        self.assertEqual(self.ask("checkin", **good)["judged"]["found"][0]["id"], "neck")
        for bad in ({}, {**good, "role": "x"}, {**good, "answers": {}}, {**good, "flags": ["x"]},
                    {**good, "answers": {**good["answers"], "neck": 9}}, {**good, "flags": [[]]}):
            self.assertFalse(self.ask("checkin", **bad)["ok"], bad)
        self.assertEqual(self.ask("strain")["checks"], 1)
        self.assertIn("Work strain check", self.ask("report")["html"])

    def test_sitting_tracking(self):
        for m in (0, 1, 2, 10, 11):
            self.a.seen_active(NOW + m * 60)
        self.a.end_sitting()
        self.assertEqual([(x["s"] - NOW, x["e"] - NOW) for _, x in self.a.store.all("sit")], [(0, 120), (600, 660)])
        for m in range(0, 70):
            self.a.seen_active(NOW + 9000 + m * 60)
        self.a.end_sitting()
        rows = [x for _, x in self.a.store.all("sit")]
        self.assertGreater(len(rows), 3)  # saved in pieces
        self.assertEqual(len(S.sittings([], rows)), 3)

    def test_research_file(self):
        self.assertFalse(self.ask("research", agree=True)["ok"])  # no check yet
        self.history(5)
        self.ask("note", text="secret-marker")
        self.ask("checkin", **answers(neck=2))
        self.assertFalse(self.ask("research")["ok"])
        r = self.ask("research", agree=True)
        body = "".join(r["files"].values())
        self.assertIn(r["participant"], r["files"]["sittings.csv"])
        self.assertEqual(r["participant"], self.ask("research", agree=True)["participant"])
        for leak in ("secret-marker", time.strftime("%Y-"), str(int(time.time()))[:6], "sim"):
            self.assertNotIn(leak, body.replace("similar", ""), leak)
        for name in ("checkins.csv", "sittings.csv", "quicktests.csv"):
            lines = r["files"][name].splitlines()
            self.assertEqual(len({x.count(",") for x in lines}), 1, name)
        self.ask("checkin", **answers(age="Under 18"))
        self.assertFalse(self.ask("research", agree=True)["ok"])
