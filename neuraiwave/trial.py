"""Break experiment: a randomised trial on one person.

Days of computer use come in pairs. In each pair a coin toss decides which day
gets break reminders. Results stay hidden until the end. See docs/RESEARCH.md.
"""
import datetime as dt
import itertools
import secrets
import statistics as st

from . import strain

PAIRS = 7
DAYS = 2 * PAIRS
LIMIT_DAYS = 42            # calendar days after which it ends anyway
SIT_LIMIT = 45 * 60        # reminder after this long without a break
REPEAT = 20 * 60
DAY_START = 4              # a day runs from 04:00, so late evenings count as the same day
MIN_DAYS = 5               # days with data needed of each kind
EARLY, LATER = 30 * 60, 2 * 3600    # computer time within a day, for typing drift
REAL_P = .05

# key: (name, unit, smallest difference treated as real). Discomfort is the main outcome.
OUTCOMES = {
    "pain": ("Discomfort", "out of 10", 1.0),
    "tired": ("Tiredness", "out of 10", 1.0),
    "drift": ("Typing slowdown through the day", "%", 3.0),
    "longest": ("Longest sitting", "min", 10.0),
}


def schedule():
    """1 means reminders. One of each in every pair."""
    out = []
    for _ in range(PAIRS):
        first = secrets.randbelow(2)
        out += [first, 1 - first]
    return out


def day_key(t):
    return (dt.datetime.fromtimestamp(t) - dt.timedelta(hours=DAY_START)).date().isoformat()


def state(trial, days, now):
    """'running', 'finished' or 'stopped'."""
    if trial.get("stopped"):
        return "stopped"
    today = day_key(now)
    over = len(days) >= DAYS and max(d["day"] for d in days) < today
    late = (dt.date.fromisoformat(today) - dt.date.fromisoformat(day_key(trial["t"]))).days > LIMIT_DAYS
    return "finished" if over or late else "running"


def should_remind(arm, sitting_since, last_active, last_reminder):
    return bool(arm) and last_active - sitting_since >= SIT_LIMIT and last_active - last_reminder >= REPEAT


def drift(sits):
    """How much slower typing is after 2 hours of computer time than in the first half hour, in percent.

    Counts computer time across the whole day, so it works whether or not breaks were taken."""
    early, late, used = [], [], 0
    names = [w["k"] for s in sits for w in s["w"]]
    if not names:
        return None
    k = max(sorted(set(names)), key=names.count)
    for s in sits:
        for w in s["w"]:
            at = used + w["t"] - s["s"]
            if w["k"] == k and at <= EARLY:
                early.append(w["f"])
            elif w["k"] == k and at >= LATER:
                late.append(w["f"])
        used += s["e"] - s["s"]
    if min(len(early), len(late)) < strain.MIN_EACH:
        return None
    return round(strain.rise(early, late, "latency"), 1)


def rows(days, windows, sits):
    """One line per trial day with every outcome. None where it was not measured."""
    by_day = {}
    for s in strain.sittings(windows, sits):
        by_day.setdefault(day_key(s["s"]), []).append(s)
    out = []
    for d in sorted(days, key=lambda d: d["n"]):
        mine = by_day.get(d["day"], [])
        out.append({"n": d["n"], "day": d["day"], "arm": d["arm"], "reminders": d.get("reminders", 0),
                    "pain": d.get("pain"), "tired": d.get("tired"), "drift": drift(mine),
                    "longest": round(max(s["e"] - s["s"] for s in mine) / 60) if mine else None,
                    "hours": round(sum(s["e"] - s["s"] for s in mine) / 3600, 2) if mine else None})
    return out


def compare(table, key):
    """Reminder days minus other days, and how often chance alone gives at least that.

    Exact test: swaps the two days inside every pair, as the coin toss could have."""
    got = [(r["n"] // 2, r["arm"], r[key]) for r in table if r[key] is not None]
    on, off = ([v for _, a, v in got if a == arm] for arm in (1, 0))
    out = {"on": round(st.mean(on), 1) if on else None, "off": round(st.mean(off), 1) if off else None,
           "n_on": len(on), "n_off": len(off), "diff": None, "p": None}
    if min(len(on), len(off)) < MIN_DAYS:
        return out
    seen = st.mean(on) - st.mean(off)
    pairs = sorted({p for p, _, _ in got})
    hits = total = 0
    for flips in itertools.product((0, 1), repeat=len(pairs)):
        flip = dict(zip(pairs, flips))
        a = [v for p, arm, v in got if arm ^ flip[p]]
        b = [v for p, arm, v in got if not arm ^ flip[p]]
        if a and b:
            total += 1
            hits += abs(st.mean(a) - st.mean(b)) >= abs(seen) - 1e-9
    return {**out, "diff": round(seen, 1), "p": round(hits / total, 3)}


def result(table):
    """The verdict rests on discomfort alone, chosen beforehand. The rest is background."""
    out = {k: compare(table, k) for k in OUTCOMES}
    main = out["pain"]
    if main["p"] is None:
        title = "Not enough ratings"
        text = f"At least {MIN_DAYS} rated days of each kind are needed. You can run the experiment again."
    elif main["p"] <= REAL_P and abs(main["diff"]) >= OUTCOMES["pain"][2]:
        better = main["diff"] < 0
        title = "You felt better on reminder days" if better else "You felt worse on reminder days"
        text = (f"Discomfort was {abs(main['diff'])} points {'lower' if better else 'higher'} out of 10. Chance alone gives a "
                f"difference this big in about {max(1, round(100 * main['p']))} of 100 experiments.")
        if better:
            text += " Keeping the reminders looks worthwhile for you."
    else:
        title = "No clear difference"
        text = ("Reminder days and other days felt about the same, or the difference could easily be chance. "
                "Two weeks can only show large effects, so this does not prove that breaks do nothing.")
    return {"title": title, "text": text, "outcomes": out, "followed": followed(out["longest"])}


def followed(longest):
    """Did the reminders change anything? If not, the result says little about breaks."""
    if longest["diff"] is None:
        return ""
    if longest["diff"] <= -OUTCOMES["longest"][2]:
        return "You did sit for shorter stretches on reminder days."
    return "Your sittings were about as long on reminder days, so this says little about whether breaks help."


NOTES = (
    "This shows what happened to you, not what happens to people in general.",
    "You can tell which days have reminders, and expecting to feel better can change how you feel.",
    "A busy or stressful day can change your ratings more than breaks do.",
    "Reminders only suggest a break. If pain gets worse or worries you, stop and see a doctor.",
)
