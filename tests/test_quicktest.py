import os, random, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from neuraiwave import quicktest as Q  # noqa: E402


def typist(hold=110, step=220, fix=0, n=6, left=1.0, seed=1):
    """Types sentences perfectly, with some letters corrected on the way."""
    rng, parts = random.Random(seed), []
    for text in Q.SENTENCES[:n]:
        strokes, t = [], 1000.0
        for ch in text:
            todo = [("s", "-")] if ch == " " else [("a", rng.choice("LR"))]
            if rng.random() < fix:
                todo = [("a", "L"), ("b", "-")] + todo
            for c, s in todo:
                strokes.append({"p": t, "h": max(20, rng.gauss(hold, 10)) * (left if s == "L" else 1), "c": c, "s": s})
                t += max(60, rng.gauss(step, 30))
        parts.append((text, text, strokes))
    return parts


class Quick(unittest.TestCase):
    def test_numbers_are_right(self):
        r = Q.score(typist())
        self.assertAlmostEqual(r["hold"], 110, delta=3)
        self.assertAlmostEqual(r["wpm"], 60_000 / 220 / 5, delta=2.5)
        self.assertEqual((r["fix"], r["errors"]), (0, 0))
        self.assertAlmostEqual(r["asym"], 0, delta=.05)
        self.assertEqual(Q.clean(r), r)

    def test_judgement(self):
        self.assertFalse(Q.judge(Q.score(typist()))["unusual"])
        self.assertTrue(Q.judge(Q.score(typist(hold=190)))["unusual"])
        self.assertTrue(Q.judge(Q.score(typist(fix=.3)))["unusual"])
        slow = Q.judge(Q.score(typist(step=600)))
        self.assertFalse(slow["unusual"])  # slow typing is mostly practice
        self.assertIn("Slower than most", slow["rows"][2][2])
        self.assertIn("left", Q.judge(Q.score(typist(left=1.3)))["rows"][3][1])

    def test_compares_with_own_tests_after_three(self):
        r = Q.score(typist())
        self.assertNotIn("earlier", str(Q.judge(r, [r, r])))
        self.assertIn("Your earlier tests: ", str(Q.judge(r, [r, r, r])))

    def test_never_names_a_disease_as_a_result(self):
        for p in (typist(hold=300, fix=.3), typist()):
            text = str(Q.judge(Q.score(p))).lower()
            for word in ("parkinson", "alzheimer", "sclerosis", "stroke", "you have a"):
                self.assertNotIn(word, text)
        self.assertIn("may not be accurate", Q.NOTES[0])

    def test_refuses_poor_tests(self):
        for parts in ([], typist(n=1), [(a, "x" * len(b), s) for a, b, s in typist()]):
            with self.assertRaises(Q.Incomplete):
                Q.score(parts)

    def test_distance(self):
        self.assertEqual([Q.distance(*p) for p in (("road", "riad"), ("commitee", "committee"), ("", "abc"), ("a", "a"))],
                         [1, 1, 3, 0])

    def test_long_pauses_do_not_break_it(self):
        parts = typist()
        for s in parts[0][2][20:]:
            s["p"] += 20_000
        self.assertLess(Q.score(parts)["rhythm"], 1)


if __name__ == "__main__":
    unittest.main()
