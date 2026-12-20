"""One-minute typing test, for people who do not want to wait for a baseline.

It compares one test with other people, so it is much less certain than the
main result, which compares a person with themselves. See docs/EVIDENCE.md.
"""
import math
import statistics as st

from .features import MIN_STROKES, TYPING, iqr

SECONDS = 60
MAX_GAP_MS = 5000  # the study below left out longer gaps too

# Dhakal et al. 2018, table 3: 168,960 people copying English sentences.
# Speed: the middle 80%. The others: mean plus or minus two standard deviations.
SPEED = (26, 78)
HOLD = (68, 164)
FIX_MAX = 15.3

NOTES = (
    "This quick test may not be accurate. It is not a diagnosis.",
    "It compares you with other people, not with your own usual typing. A normal result cannot rule "
    "out a problem, and an unusual one is often harmless.",
    "Even the careful research version of a typing test missed about 3 in 10 people with early "
    "Parkinson's and wrongly flagged about 2 in 10 healthy people. This one has not been checked on patients.",
    "The comparison group was young (24 on average) and typed in English. Age, another main language, "
    "little practice, the keyboard, tiredness or a sore hand can all change the numbers.",
    "Keep NeurAiWave running for the 14-day result, which is more reliable. If you feel unwell or have "
    "symptoms, see a doctor whatever this test says.",
)

SENTENCES = (
    "The small boat drifted slowly past the old stone bridge.",
    "We bought fresh bread and a jar of honey at the market.",
    "Please leave the window open if the room gets too warm.",
    "My uncle waters the garden early every morning.",
    "The train was late, so they walked home along the river.",
    "She found a blue scarf under the chair near the door.",
    "Most of the birds had already left before the first snow.",
    "He likes to read for an hour after dinner with some tea.",
    "The children painted a bright picture of the whole town.",
    "It rained all day, but the evening was clear and quiet.",
    "Our teacher told a long story about a clever grey fox.",
    "They planned a short trip to the hills for next weekend.",
    "A warm light came from the kitchen at the end of the hall.",
    "The shop on the corner sells paper, pens and good coffee.",
)


class Incomplete(Exception):
    pass


def distance(a, b):
    """Smallest number of single-letter changes that turns a into b."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def score(parts):
    """parts: (shown text, typed text, strokes) for each sentence. Strokes hold no letters."""
    chars = errors = ms = 0
    gaps, keys = [], []
    for shown, typed, strokes in parts:
        if len(strokes) < 2:
            continue
        chars += len(typed)
        errors += distance(typed, shown[:len(typed)])
        for a, b in zip(strokes, strokes[1:]):
            if b["p"] - a["p"] <= MAX_GAP_MS:
                gaps.append(b["p"] - a["p"])
        ms += strokes[-1]["p"] - strokes[0]["p"]
        keys += strokes
    holds = [s for s in keys if s["c"] in TYPING and 0 < s["h"] < 1500]
    if len(holds) < MIN_STROKES or chars < MIN_STROKES or not ms:
        raise Incomplete("There was too little typing to measure. Please try again.")
    if errors > .25 * chars:
        raise Incomplete("The text did not match well enough to measure. Please try again.")
    out = {"wpm": chars / 5 / (ms / 60_000), "hold": st.mean(s["h"] for s in holds),
           "fix": 100 * sum(s["c"] == "b" for s in keys) / len(keys),
           "errors": 100 * errors / chars, "rhythm": iqr(gaps) / max(st.median(gaps), 1)}
    sides = [[s["h"] for s in holds if s["s"] == side] for side in "LR"]
    if min(map(len, sides)) >= 20:
        out["asym"] = math.log(st.median(sides[0]) / st.median(sides[1]))
    return {k: round(v, 3) for k, v in out.items()}


LIMITS = {"wpm": (1, 300), "hold": (10, 1500), "fix": (0, 100), "errors": (0, 25), "rhythm": (0, 50),
          "asym": (-5, 5)}


def clean(values):
    """Check numbers from outside. Raises ValueError or TypeError."""
    if not isinstance(values, dict) or not LIMITS.keys() - {"asym"} <= values.keys() <= LIMITS.keys():
        raise ValueError("fields")
    out = {k: float(v) for k, v in values.items()}
    if not all(LIMITS[k][0] <= v <= LIMITS[k][1] for k, v in out.items()):
        raise ValueError("range")
    return out


def judge(r, earlier=()):
    """Plain words for one test: title, what to do, and one line per measurement."""
    unusual = []
    if r["hold"] > HOLD[1]:
        unusual.append("you held keys longer than most people")
    if r["fix"] > FIX_MAX:
        unusual.append("you corrected more than most people")
    if unusual:
        title = "Outside the usual range"
        step = (" and ".join(unusual).capitalize() + ". That is often harmless. Repeat the test on another day, "
                "rested and on your normal keyboard. If it stays like this, or you have noticed shaking, "
                "stiffness, weakness or memory trouble, mention it to a doctor.")
    else:
        title = "Within the usual range"
        step = "Nothing stood out in this test. That does not rule out a problem."
    was = {k: st.median(e[k] for e in earlier) for k in ("wpm", "hold", "fix")} if len(earlier) >= 3 else {}

    def line(name, key, text, digits, compare):
        own = f" Your earlier tests: {was[key]:.{digits}f}." if was else ""
        return name, text, compare + own

    hold = "longer than most" if r["hold"] > HOLD[1] else "shorter than most" if r["hold"] < HOLD[0] else "usual"
    speed = "slower than most" if r["wpm"] < SPEED[0] else "faster than most" if r["wpm"] > SPEED[1] else "usual"
    rows = [
        line("Key hold time", "hold", f"{r['hold']:.0f} ms", 0,
             f"{hold.capitalize()}. Most people: {HOLD[0]} to {HOLD[1]} ms."),
        line("Corrections", "fix", f"{r['fix']:.1f}%", 1,
             f"{'More than most' if r['fix'] > FIX_MAX else 'Usual'}. Most people: up to {FIX_MAX:.0f}% of keys."),
        line("Speed", "wpm", f"{r['wpm']:.0f} words/min", 0,
             f"{speed.capitalize()}. Most people: {SPEED[0]} to {SPEED[1]}. This mainly shows practice, not health."),
    ]
    if "asym" in r:
        pct = 100 * (math.exp(abs(r["asym"])) - 1)
        side = "left" if r["asym"] > 0 else "right"
        rows.append(("Left and right hand", "About equal" if pct < 5 else f"{pct:.0f}% longer on the {side}",
                     "There is no published usual range. Watch whether it changes between tests."))
    return {"unusual": bool(unusual), "title": title, "step": step, "rows": rows}
