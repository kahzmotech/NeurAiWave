"""De-identified export for a study. The person saves the file and decides who gets it."""
import csv
import datetime as dt
import io

from . import __version__, checkin, strain

README = """NeurAiWave study file, version {version}

Saved by the participant. It holds no typed text, letters, names, notes, dates
or device names. Days count from the participant's first day (day 0).

This is de-identified, not guaranteed anonymous: work hours and answers could
still point to someone in a small group. Store it like personal health data.

checkins.csv  one row per work strain check. Answers: 0 never, 1 sometimes, 2 often, 3 most days
              flag_* are yes (1) or no (0). Questions are listed below.
sittings.csv  one row per sitting (computer use without a 5 minute gap).
              fresh_*: first 20 minutes. late_*: after 40 minutes. Empty: too little typing.
              latency and hold are medians in ms. fix is corrections per 100 keys.
              n_*: how many stretches of about 90 seconds were measured.
quicktests.csv  one row per one-minute typing test.
trialdays.csv  one row per day of a finished or stopped break experiment.
              arm is 1 on days assigned to reminders, followed or not. Days come in pairs
              (0 and 1, 2 and 3, ...) with the order inside each pair chosen at random.
              discomfort and tiredness are ratings from 0 to 10. drift is how much slower
              typing was, in percent, after 2 hours of computer time than in the first 30 minutes.

The questions and cut-offs are not a validated instrument.

Questions
{questions}
"""


def table(head, rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(head)
    w.writerows(rows)
    return out.getvalue()


def build(pid, windows, sits, checks, tests, localtime, trials=()):
    """{file name: text}. localtime turns a timestamp into struct_time."""
    rows = strain.sittings(windows, sits)
    stamps = [r["s"] for r in rows] + [c["t"] for c in checks] + [t["t"] for t in tests]
    ordinal = lambda t: dt.date(*localtime(t)[:3]).toordinal()
    first = ordinal(min(stamps)) if stamps else 0
    day = lambda t: ordinal(t) - first
    trial_day = lambda d: dt.date.fromisoformat(d).toordinal() - first
    blank = lambda v: "" if v is None else v
    part = ("latency", "hold", "fix")
    out = []
    for r in rows:
        fresh, late = strain.parts(r)
        line = [pid, day(r["s"]), localtime(r["s"]).tm_hour, round((r["e"] - r["s"]) / 60, 1)]
        for p in (fresh, late):
            line.append(len(p))
            line += [round(strain.st.mean(x[f] for x in p) if f == "fix" else strain.st.median(x[f] for x in p), 2)
                     if len(p) >= strain.MIN_EACH else "" for f in part]
        out.append(line)
    return {
        "README.txt": README.format(version=__version__, questions="\n".join(
            [f"{k}: {t}" for k, t in checkin.TEXT.items()] + [f"flag_{k}: {t}" for k, (_, t) in checkin.FLAGS.items()])),
        "checkins.csv": table(
            ["participant", "day", "role", "age", "hours", *checkin.IDS, *("flag_" + f for f in checkin.FLAGS)],
            [[pid, day(c["t"]), c["role"], c["age"], c["hours"], *(c["answers"][i] for i in checkin.IDS),
              *(int(f in c["flags"]) for f in checkin.FLAGS)] for c in checks]),
        "sittings.csv": table(["participant", "day", "start_hour", "minutes",
                               *(f"{p}_{f}" for p in ("fresh", "late") for f in ("n", *part))], out),
        "quicktests.csv": table(["participant", "day", "wpm", "hold", "fix", "errors", "rhythm", "asym"],
                                [[pid, day(t["t"]), *(t.get(k, "") for k in ("wpm", "hold", "fix", "errors", "rhythm", "asym"))]
                                 for t in tests]),
        "trialdays.csv": table(["participant", "experiment", "state", "day", "trial_day", "arm", "reminders", "discomfort",
                                "tiredness", "drift", "longest_min", "computer_hours"],
                               [[pid, n, state, trial_day(r["day"]), r["n"], r["arm"], r["reminders"],
                                 *(blank(r[k]) for k in ("pain", "tired", "drift", "longest", "hours"))]
                                for n, state, rows in trials for r in rows]),
    }
