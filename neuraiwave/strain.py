"""Work strain from sittings: how typing wears during a sitting, and recovers after a break.

A sitting is computer use without a 5 minute gap. Everything is compared within
the same sitting of the same person, so no 14-day baseline is needed. See docs/RESEARCH.md.
"""
import math
import random
import statistics as st
import time

BREAK = 5 * 60
OLD_WINDOW = 90            # windows stored before lengths were kept
SPAN_DAYS = 60             # sittings used for wear
HABIT_DAYS = 14
FRESH, LATE = 20 * 60, 40 * 60    # first 20 minutes, and everything after 40
MIN_EACH = 2               # measured stretches needed in each part
MIN_SITTINGS = 8
MIN_PAIRS = 5
BIN = 15
LONG = 60 * 60

# name, unit, smallest rise treated as real. Percent for times, points for corrections.
WEAR = {"latency": ("Time between keys", "%", 4.0), "hold": ("Key hold time", "%", 3.0),
        "fix": ("Corrections", "per 100 keys", 1.0)}


def sittings(windows, sits=()):
    """Merge typing and other activity into [{"s", "e", "w"}], oldest first."""
    spans = [(w["t"] - w.get("d", OLD_WINDOW), w["t"], w) for w in windows]
    spans += [(x["s"], x["e"], None) for x in sits]
    out = []
    for s, e, w in sorted(spans, key=lambda x: x[:2]):
        if not out or s - out[-1]["e"] >= BREAK:
            out.append({"s": s, "e": e, "w": []})
        out[-1]["e"] = max(out[-1]["e"], e)
        if w and w.get("f") and not w.get("skip"):
            out[-1]["w"].append(w)
    return out


def parts(sitting):
    """Measured stretches early and late in one sitting, on its most used keyboard."""
    if not sitting["w"]:
        return [], []
    names = [w["k"] for w in sitting["w"]]
    k = max(sorted(set(names)), key=names.count)
    rows = [(w["t"] - sitting["s"], w["f"]) for w in sitting["w"] if w["k"] == k]
    return [f for t, f in rows if t <= FRESH], [f for t, f in rows if t >= LATE]


def rise(before, after, f):
    if f == "fix":
        return st.mean(x[f] for x in after) - st.mean(x[f] for x in before)
    return 100 * math.log(st.median(x[f] for x in after) / max(st.median(x[f] for x in before), 1))


def spread(values, seed=1, n=800):
    """Middle value and the range it falls in for 98% of resamples of the sittings."""
    rng = random.Random(seed)
    mids = sorted(st.median(rng.choices(values, k=len(values))) for _ in range(n))
    return st.median(values), mids[int(.01 * n)], mids[int(.99 * n) - 1]


def wear(sits):
    """Compare late with early typing inside each sitting."""
    pairs = [(f, l) for f, l in map(parts, sits) if min(len(f), len(l)) >= MIN_EACH]
    out = {"sittings": len(pairs), "needed": MIN_SITTINGS, "ready": len(pairs) >= MIN_SITTINGS,
           "measures": {}, "worn": [], "curve": []}
    if not out["ready"]:
        return out
    for f, (_, _, floor) in WEAR.items():
        mid, lo, hi = spread([rise(a, b, f) for a, b in pairs])
        out["measures"][f] = [round(mid, 2), round(lo, 2), round(hi, 2)]
        if lo > 0 and mid >= floor:
            out["worn"].append(f)
    bins = {}
    for s in sits:
        fresh, late = parts(s)
        if min(len(fresh), len(late)) < MIN_EACH:
            continue
        base = st.median(x["latency"] for x in fresh)
        mine = {}
        for w in s["w"]:
            mine.setdefault(int((w["t"] - s["s"]) // 60 // BIN), []).append(w["f"]["latency"])
        for b, v in mine.items():
            bins.setdefault(b, []).append(100 * (st.median(v) / base - 1))
    out["curve"] = [[f"After {b * BIN} min", round(st.median(v), 1)]
                    for b, v in sorted(bins.items()) if len(v) >= MIN_PAIRS]
    return out


def recovery(sits):
    """After a break, how far key-to-key time still is from the sitting before. Percent."""
    groups = {"short": [], "long": []}
    for a, b in zip(sits, sits[1:]):
        gap = b["s"] - a["e"]
        fresh, late = parts(a)
        again, _ = parts(b)
        if gap > 3 * 3600 or min(len(fresh), len(late), len(again)) < MIN_EACH:
            continue
        groups["short" if gap < 15 * 60 else "long"].append(rise(fresh, again, "latency"))
    return {k: {"n": len(v), "left": round(st.median(v), 1) if len(v) >= MIN_PAIRS else None}
            for k, v in groups.items()}


def habits(sits, now):
    """Plain facts about the last two weeks."""
    days, nights = {}, set()
    for x in sits:
        if x["s"] < now - HABIT_DAYS * 86400:
            continue
        a, b = time.localtime(x["s"]), time.localtime(x["e"])
        days.setdefault((a.tm_year, a.tm_yday), []).append(x["e"] - x["s"])
        if a.tm_hour < 5 or b.tm_hour < 5:
            nights.add((b.tm_year, b.tm_yday))
    if not days:
        return None
    return {"days": len(days), "hours": round(st.median(sum(v) for v in days.values()) / 3600, 1),
            "longest": round(st.median(max(v) for v in days.values()) / 60),
            "long_sittings": round(sum(v >= LONG for d in days.values() for v in d) / len(days), 1),
            "nights": len(nights)}


def analyse(windows, sits, now):
    recent = now - SPAN_DAYS * 86400
    rows = sittings([w for w in windows if w["t"] >= recent], [x for x in sits if x["e"] >= recent])
    return {"habits": habits(rows, now), "wear": wear(rows), "recovery": recovery(rows)}
