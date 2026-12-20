"""Invented typists, for demo mode and tests. Never mixed with real data."""
import random

USUAL = {"hold": 95, "hold_sd": 16, "latency": 210, "lat_sd": 70, "fix": .05,
         "pause": .02, "left": 1.0, "double": .0}


def strokes(p, rng, n=260, start=0.0, kbd="sim"):
    """One stretch of typing by a person with parameters p."""
    out, t, prev_space = [], start, 0
    for _ in range(n):
        r = rng.random()
        if r < p["fix"]:
            cat, hand = "b", "-"
        elif prev_space > 3 and r < .30:
            cat, hand, prev_space = "s", "-", 0
        else:
            cat, hand = "a", rng.choice("LR")
            prev_space += 1
        hold = max(25, rng.gauss(p["hold"] * (p["left"] if hand == "L" else 1), p["hold_sd"]))
        out.append({"k": kbd, "p": t, "h": hold, "c": cat, "s": hand, "r": 0, "x": 0})
        if rng.random() < p["double"]:
            out.append({"k": kbd, "p": t + hold + 12, "h": 30, "c": cat, "s": hand, "r": 1, "x": 0})
        t += max(60, rng.gauss(p["latency"], p["lat_sd"]))
        if rng.random() < p["pause"]:
            t += rng.uniform(1500, 6000)
    return out


def vary(p, rng, amount):
    """Ordinary variation: nobody types the same way every day."""
    tired = max(0.0, rng.gauss(0, 1))
    q = dict(p)
    for key, rel in (("hold", .05), ("hold_sd", .10), ("latency", .07), ("lat_sd", .10),
                     ("fix", .20), ("pause", .25)):
        q[key] = p[key] * max(.5, 1 + rng.gauss(0, rel * amount) + .03 * tired * amount)
    q["left"] = p["left"] + rng.gauss(0, .015 * amount)
    return q


def blend(a, b, share):
    return {k: a[k] + (b[k] - a[k]) * share for k in a}


MOTOR = dict(USUAL, hold=128, hold_sd=34, latency=265, lat_sd=110, left=1.22, fix=.07)
COGNITIVE = dict(USUAL, latency=275, lat_sd=135, pause=.085, fix=.06)
ACUTE = dict(USUAL, hold=210, hold_sd=85, latency=480, lat_sd=260, left=1.5, fix=.2,
             pause=.14, double=.03)


def desk_days(person, rng, end, days=14, kbd="sim", breaks=()):
    """Days of long sittings in which typing wears. Returns windows and sittings.

    breaks: for each day, 1 if the person took regular breaks."""
    from .features import measure
    out, sits = [], []
    for back in range(days, 0, -1):
        t = end - back * 86400 - 8 * 3600
        rests = days - back < len(breaks) and breaks[days - back]
        for _ in range(5 if rests else 3):
            today, length = vary(person, rng, .8), rng.choice([40, 45, 50] if rests else [55, 75, 100, 125])
            for m in range(4, length, 7):
                p = vary(today, rng, .5)
                p["latency"] *= 1 + .11 * m / 60
                p["fix"] *= 1 + .5 * m / 60
                s = strokes(p, rng, 110, kbd=kbd)
                out.append({"t": round(t + m * 60), "d": 60, "k": kbd, "n": len(s), "f": measure(s)})
            sits.append({"s": t, "e": t + length * 60})
            t += length * 60 + rng.choice([8, 12, 25] if rests else [8, 12, 25, 60]) * 60
    return out, sits


def history(person_by_day, rng, end, per_day=(6, 16), kbd="sim"):
    """Stored windows for each day, ending at time `end`."""
    from .features import measure
    out, total = [], len(person_by_day)
    for i, person in enumerate(person_by_day):
        today = vary(person, rng, 1)
        midnight = end - (total - 1 - i) * 86400
        for j in range(rng.randint(*per_day)):
            s = strokes(vary(today, rng, .7), rng, rng.randint(150, 320), kbd=kbd)
            out.append({"t": midnight - 36000 + j * 1800 + rng.randint(0, 600), "k": kbd,
                        "n": len(s), "f": measure(s)})
    return [w for w in out if w["t"] <= end]
