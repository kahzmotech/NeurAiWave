"""Turn anonymous keystrokes into one summary per ~90 seconds of typing."""
import math
import statistics as st

WINDOW_MS = 90_000
MAX_WINDOW_MS = 300_000
IDLE_MS = 30_000
MIN_STROKES = 60          # typing keys needed before a window is measured
BURST_GAP_MS = 1_500      # longer gaps are pauses, not typing rhythm
PAUSE_MAX_MS = 10_000     # longer still: the person was doing something else
DOUBLE_MS = 40            # same key again this fast is a bounce or tremor
TYPING = "ansp"

# name: (label, unit, smallest change treated as real)
FEATURES = {
    "hold": ("Key hold time", "ms", 4),
    "hold_var": ("Hold time unevenness", "ms", 4),
    "gap": ("Gap between keys", "ms", 8),
    "gap_var": ("Gap unevenness", "ms", 10),
    "latency": ("Key-to-key time", "ms", 8),
    "rhythm": ("Rhythm unevenness", "", 0.04),
    "speed": ("Typing speed", "keys/min", 12),
    "fix": ("Corrections", "per 100 keys", 1.0),
    "pause": ("Pauses", "per 100 keys", 1.0),
    "asym": ("Left/right hand difference", "", 0.04),
    "double": ("Accidental double presses", "per 100 keys", 0.4),
}


def iqr(values):
    q = st.quantiles(values, n=4)
    return q[2] - q[0]


def measure(strokes):
    """Features for one window, or None if this was not ordinary typing."""
    strokes = sorted(strokes, key=lambda s: s["p"])
    typing = [s for s in strokes if s["c"] in TYPING and not s["x"] and s["h"] < 1500]
    letters = [s for s in typing if s["c"] == "a"]
    n = len(typing)
    if n < MIN_STROKES or len(letters) < 0.5 * n:
        return None
    if sum(s["c"] == "s" for s in typing) < 0.03 * n:
        return None  # games and key-holding have no spaces
    if sum(s["r"] for s in typing) > 0.25 * n:
        return None
    lat, gaps, pauses, doubles = [], [], 0, 0
    for a, b in zip(strokes, strokes[1:]):
        if a["c"] not in TYPING or b["c"] not in TYPING or a["x"] or b["x"]:
            continue
        step = b["p"] - a["p"]
        gap = step - a["h"]
        if b["r"] and gap < DOUBLE_MS:
            doubles += 1
            continue
        if step <= BURST_GAP_MS:
            lat.append(step)
            gaps.append(gap)
        elif step <= PAUSE_MAX_MS:
            pauses += 1
    if len(lat) < MIN_STROKES // 2:
        return None
    holds = [s["h"] for s in typing]
    left = [s["h"] for s in letters if s["s"] == "L"]
    right = [s["h"] for s in letters if s["s"] == "R"]
    mid = max(st.median(lat), 1)
    out = {
        "hold": st.median(holds), "hold_var": iqr(holds),
        "gap": st.median(gaps), "gap_var": iqr(gaps),
        "latency": mid, "rhythm": iqr(lat) / mid, "speed": 60_000 / mid,
        "fix": 100 * sum(s["c"] == "b" and not s["x"] for s in strokes) / n,
        "pause": 100 * pauses / n, "double": 100 * doubles / n,
    }
    if min(len(left), len(right)) >= 10:
        out["asym"] = math.log(max(st.median(left), 1) / max(st.median(right), 1))
    return {k: round(v, 4) for k, v in out.items()}


class Windower:
    """Collects strokes for one keyboard and says when a window is complete."""

    def __init__(self):
        self.strokes = []

    def add(self, stroke):
        """Add a stroke. Returns the finished previous window, if there is one."""
        done = None
        if self.strokes:
            first, last = self.strokes[0]["p"], self.strokes[-1]["p"]
            idle = stroke["p"] - last > IDLE_MS
            age = stroke["p"] - first
            full = age > WINDOW_MS and len(self.strokes) >= MIN_STROKES * 1.3
            if idle or full or age > MAX_WINDOW_MS:
                done = self.flush()
        self.strokes.append(stroke)
        return done

    def stale(self, now_ms):
        return bool(self.strokes) and now_ms - self.strokes[-1]["p"] > IDLE_MS

    def flush(self):
        strokes, self.strokes = self.strokes, []
        return strokes
