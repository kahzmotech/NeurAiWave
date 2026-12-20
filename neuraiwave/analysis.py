"""Compare a person with their own past. Plain statistics, no AI."""
import datetime as dt
import statistics as st
from collections import defaultdict

from .features import FEATURES
from .patterns import PATTERNS

REF_DAYS = 14           # first typing days, frozen as "your usual"
RECENT_DAYS = 14        # calendar days compared with it
MIN_RECENT = 7          # typing days needed among those
MIN_DAY_WINDOWS = 3
WATCH, DOCTOR = 35, 60

ACUTE_MIN_WINDOWS = 100
ACUTE_MIN_DAYS = 5
ACUTE_Z = 4.0
ACUTE_FEATURES = 3
ACUTE_RUN = 3
ACUTE_SPAN = 20 * 60    # the run must fit in this many seconds
ACUTE_SIGNS = {"hold": 1, "hold_var": 1, "latency": 1, "rhythm": 1, "fix": 1,
               "pause": 1, "double": 1, "asym": 0}


def day_of(ts):
    return dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


def robust(values, floor):
    """Median and a spread that single odd values cannot distort."""
    mid = st.median(values)
    mad = st.median(abs(v - mid) for v in values)
    return mid, max(1.4826 * mad, floor)


def usable(windows):
    return [w for w in windows if w.get("f") and not w.get("skip")]


def daily(windows):
    """{keyboard: {day: {feature: median}}} for days with enough typing."""
    groups = defaultdict(lambda: defaultdict(list))
    for w in usable(windows):
        groups[w["k"]][day_of(w["t"])].append(w["f"])
    out = {}
    for k, days in groups.items():
        out[k] = {}
        for d in sorted(days):
            rows = days[d]
            if len(rows) >= MIN_DAY_WINDOWS:
                out[k][d] = {f: st.median(v) for f in FEATURES
                             if (v := [r[f] for r in rows if f in r])}
    return out


def compare(days, today):
    """One keyboard: how far have the recent days moved from its first days?"""
    names = sorted(days)
    ref = names[:REF_DAYS]
    since = (dt.date.fromisoformat(today) - dt.timedelta(days=RECENT_DAYS - 1)).isoformat()
    recent = [d for d in names[REF_DAYS:] if since <= d <= today]
    res = {"ref_days": len(ref), "recent_days": len(recent), "features": {},
           "ready": len(ref) >= REF_DAYS and len(recent) >= MIN_RECENT}
    for f, (_label, _unit, floor) in FEATURES.items():
        base = [days[d][f] for d in ref if f in days[d]]
        if len(base) < 5:
            continue
        mid, scale = robust(base, floor)
        item = {"usual": mid, "scale": scale}
        now = [days[d][f] for d in recent if f in days[d]]
        if now:
            med = st.median(now)
            z = (med - mid) / scale
            side = 1 if z >= 0 else -1
            item.update(now=med, z=z,
                        lasting=sum(side * (v - mid) / scale > .75 for v in now) / len(now))
        res["features"][f] = item
    return res


def match_patterns(features):
    out = []
    for key, p in PATTERNS.items():
        score, parts = 0.0, []
        for f, (weight, direction) in p["weights"].items():
            item = features.get(f)
            if not item or "z" not in item:
                continue
            z = abs(item["z"]) if direction == 0 else item["z"] * direction
            part = min(max((z - .75) / 2.25, 0), 1) * item["lasting"]
            score += weight * part
            if part > .15:
                parts.append(f)
        if not any(abs(features.get(f, {}).get("z", 0)) >= 1.5 for f in p["needs"]):
            score = min(score, .3)
        score = round(100 * score)
        level = "doctor" if score >= DOCTOR else "watch" if score >= WATCH else "steady"
        out.append({"id": key, "score": score, "level": level, "because": parts})
    return sorted(out, key=lambda r: -r["score"])


def trends(windows, now):
    by_kbd = daily(windows)
    today = day_of(now)
    results = {k: compare(d, today) for k, d in by_kbd.items()}
    ready = {k: r for k, r in results.items() if r["ready"]}
    if not ready:
        best = max(results.values(), key=lambda r: (r["ref_days"], r["recent_days"]),
                   default={"ref_days": 0, "recent_days": 0})
        return {"level": "learning", "patterns": [], "features": {}, "keyboard": None,
                "ref_days": best["ref_days"], "recent_days": best["recent_days"]}
    # The keyboard used most lately decides: mixing keyboards would blur both.
    main = max(ready, key=lambda k: ready[k]["recent_days"])
    pats = match_patterns(ready[main]["features"])
    level = pats[0]["level"] if pats else "steady"
    return {"level": level, "patterns": pats, "features": ready[main]["features"],
            "keyboard": main, "ref_days": ready[main]["ref_days"],
            "recent_days": ready[main]["recent_days"]}


class AcuteDetector:
    """Looks for a sudden, severe change over the last few windows."""

    def __init__(self, windows):
        self.hist = defaultdict(list)
        for w in usable(windows):
            self.hist[w["k"]].append(w)
        self.run = []
        self.refs = {}

    def reference(self, kbd):
        rows = self.hist[kbd]
        if kbd in self.refs and len(rows) - self.refs[kbd][0] < 50:
            return self.refs[kbd][1]
        ref = None
        if len(rows) >= ACUTE_MIN_WINDOWS and len({day_of(w["t"]) for w in rows}) >= ACUTE_MIN_DAYS:
            rows = rows[-3000:]
            ref = {f: robust(v, 1.5 * FEATURES[f][2]) for f in ACUTE_SIGNS
                   if len(v := [w["f"][f] for w in rows if f in w["f"]]) >= 50}
        self.refs[kbd] = (len(self.hist[kbd]), ref)
        return ref

    def extremes(self, w):
        ref = self.reference(w["k"])
        if not ref:
            return {}
        out = {}
        for f, direction in ACUTE_SIGNS.items():
            if f in ref and f in w["f"]:
                z = (w["f"][f] - ref[f][0]) / ref[f][1]
                z = abs(z) if direction == 0 else z * direction
                if z >= ACUTE_Z:
                    out[f] = round(z, 1)
        return out

    def add(self, w):
        """Returns the run of windows when it becomes an emergency, else None."""
        if not w.get("f"):
            return None
        ex = self.extremes(w)
        if len(ex) < ACUTE_FEATURES:
            self.run = []
            self.hist[w["k"]].append(w)
            return None
        # Extreme windows stay out of the reference so they cannot hide the next.
        self.run = [r for r in self.run if w["t"] - r[0]["t"] <= ACUTE_SPAN] + [(w, ex)]
        if len(self.run) < ACUTE_RUN:
            return None
        run, self.run = self.run, []
        return run
