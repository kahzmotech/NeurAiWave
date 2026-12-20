"""Background agent: receives keystroke timings, stores, analyses, alerts."""
import asyncio
import contextlib
import datetime as dt
import json
import os
import random
import secrets
import signal
import socket
import sqlite3
import statistics
import struct
import subprocess
import sys
import time
from collections import deque

from . import __version__, analysis, backup, checkin, quicktest, research, strain, trial, keys, netlock, paths, pet, report, sim
from .features import FEATURES, Windower, measure
from .paths import launcher
from .llm import MODEL_NAME, LocalModel, ModelError, template

from .patterns import LEVEL_TEXT
from .store import Store, WrongKey

NUMBERS = {"US": "911", "CA": "911", "MX": "911", "PH": "911", "GB": "999", "IE": "112",
           "AU": "000", "NZ": "111", "JP": "119", "CN": "120", "BR": "192", "SG": "995",
           "HK": "999", "MY": "999", "BD": "999", "PK": "1122", "KR": "119", "IN": "112"}
SAME_ALERT = 6 * 3600     # after an answered check, do not ask again for this long
UNANSWERED = 3600         # a check nobody answered holds back the next one only this long
TAGS = ("Slept badly", "Unwell", "Alcohol", "Sore hand", "New medicine", "Stressed")
SIT_CHUNK = 30 * 60
ANSWERS = ("signs", "no_signs", "other_person", "closed")


def local_emergency_number(localtime="/etc/localtime", table="/usr/share/zoneinfo/zone.tab"):
    """Guess from the time zone. Language is no guide: en_US is used everywhere."""
    try:
        zone = os.path.realpath(localtime).split("/zoneinfo/", 1)[1]
        with open(table) as f:
            for line in f:
                cols = line.rstrip("\n").split("\t")
                if len(cols) > 2 and cols[2] == zone:
                    return NUMBERS.get(cols[0], "112")
    except (OSError, IndexError):
        pass
    return "112"


DEFAULTS = {"consent": False, "paused": False, "popups": True, "auto_explain": True,
            "emergency": "", "contact": "", "keep_days": 730, "since": 0, "backup": 0,
            "breaks": False, "seen": ""}
# Every kind of record with an age, and the field that holds it. "window" and "settings" are handled apart.
AGES = {"sit": "e", "trial": "t", "trialday": "trial", "alert": "t", "note": "t", "explanation": "t", "tap": "t",
        "typing": "t", "checkin": "t"}
EDITABLE = {"breaks": bool, "popups": bool, "auto_explain": bool, "emergency": str, "contact": str, "keep_days": int}


class Refused(Exception):
    """A request that cannot be done. The message is shown to the user."""


class Agent:
    def __init__(self, data, run, sealer=None, demo=False, capture=None, notify=None, model=None):
        self.data, self.run_path, self.demo = data, run, demo
        self.keys = keys.KeyStore(os.path.join(data, "key.json"), sealer)
        self.db_path = os.path.join(data, "records.db")
        self.capture = capture or os.environ.get("NEURAIWAVE_CAPTURE_SOCKET",
                                                 "/run/neuraiwave/capture.sock")
        self.notify = notify or self.open_popup
        self.model = model or LocalModel(paths.model_dir(), run)
        self.store = None
        self.error = self.trouble = ""
        self.capture_state = "off"
        self.kbd_names = {}
        self.writer = None
        self.explaining = None
        self.pet_path = os.path.join(data, "pet.json")
        self.pet = pet.load(self.pet_path)
        self.pet_proc, self.pet_falls, self.serving = None, 0, False
        self.last_key = time.monotonic()
        self.tasks = set()
        self.reset_live()
        if self.keys.exists():
            try:
                if not self.keys.info()["passphrase"]:
                    self.open_store(None)
            except (keys.SealError, WrongKey) as e:
                self.error = f"Your data could not be opened: {e}"
            except Exception as e:  # damaged files: say so, rather than crash at every start
                self.error = f"Your data could not be opened. The files may be damaged ({type(e).__name__})."

    # ---- state -----------------------------------------------------------
    def reset_live(self):
        self.windowers = {}
        self.live = deque(maxlen=3000)  # more than anyone types in a minute
        self.trend_cache = self.day_cache = self.strain_cache = None
        self.sit = None  # the sitting going on now: [start, last activity]
        self.sit_since = self.last_reminder = self.asked_day = None
        self.acute = None

    def open_store(self, passphrase):
        self.store = Store(self.db_path, self.keys.open(passphrase))
        try:
            self.settings = self.store.one("settings", DEFAULTS)
            if not self.settings["emergency"]:
                self.settings["emergency"] = local_emergency_number()
            self.apply_retention()
            self.acute = analysis.AcuteDetector(self.windows())
        except Exception:
            self.store.close()
            self.store = None
            raise
        self.error = ""

    def save_settings(self):
        self.store.set_one("settings", self.settings)

    def windows(self):
        since = self.settings["since"]
        return [w for _, w in self.store.all("window") if w["t"] >= since]

    def trend(self):
        if self.trend_cache is None:
            self.trend_cache = analysis.trends(self.windows(), time.time())
        return self.trend_cache

    def expired(self, days):
        """Records older than this many days. Only settings and the days that taught the usual are kept for longer."""
        limit = time.time() - days * 86400
        out = [i for kind, field in AGES.items() for i, x in self.store.all(kind) if x[field] < limit]
        rows = [(i, w) for i, w in self.store.all("window") if w["t"] < limit]
        if rows:
            keep = {k: set(sorted(d)[:analysis.REF_DAYS]) for k, d in analysis.daily(self.windows()).items()}
            out += [i for i, w in rows if analysis.day_of(w["t"]) not in keep.get(w["k"], ())]
        return out

    def apply_retention(self):
        self.pruned = time.time()
        self.store.delete(self.expired(self.settings["keep_days"]))
        self.strain_cache = None

    def state(self):
        if self.error:
            return "error"
        if not self.keys.exists():
            return "new"
        if not self.store:
            return "locked"
        if self.settings["paused"]:
            return "paused"
        return {"on": "running"}.get(self.capture_state, "no-capture")

    def active(self):
        return bool(self.store and self.settings["consent"] and not self.settings["paused"])

    # ---- keystrokes ------------------------------------------------------
    def stroke(self, s):
        now_ms = time.monotonic() * 1000
        self.live.append(now_ms)
        self.last_key = now_ms / 1000
        done = self.windowers.setdefault(s["k"], Windower()).add(s)
        if done:
            self.finish_window(done)

    def finish_window(self, strokes):
        ago = max(0, time.monotonic() - strokes[-1]["p"] / 1000)
        self.add_window({"t": round(time.time() - ago), "k": strokes[0]["k"],
                         "n": len(strokes), "f": measure(strokes),
                         "d": round((strokes[-1]["p"] - strokes[0]["p"]) / 1000)})

    def add_window(self, w):
        self.store.put("window", w)
        self.trouble = ""
        self.trend_cache = self.day_cache = self.strain_cache = None
        run = self.acute.add(w)
        if run:
            self.raise_alert(run)
        if w["f"]:
            self.maybe_explain()

    def flush_windows(self, only_stale=True):
        now_ms = time.monotonic() * 1000
        for w in self.windowers.values():
            if w.strokes and (not only_stale or w.stale(now_ms)):
                self.finish_window(w.flush())

    # ---- sittings ---------------------------------------------------------
    def end_sitting(self):
        if self.sit and self.sit[1] > self.sit[0]:
            self.store.put("sit", {"s": round(self.sit[0]), "e": round(self.sit[1])})
            self.strain_cache = None
        self.sit = None

    def last_input(self, idle):
        """When something was last used, or None. Without GNOME only the keyboard is known."""
        if idle is None and self.live:
            idle = time.monotonic() - self.live[-1] / 1000
        return time.time() - idle if idle is not None and idle < 90 else None

    def seen_active(self, last):
        """last: when any key, mouse or touchpad was last used. Never what was done."""
        if self.sit and last - self.sit[1] >= strain.BREAK:
            self.end_sitting()
        if not self.sit:
            self.sit = [last, last]
            self.sit_since, self.last_reminder = last, 0
        self.sit[1] = max(last, self.sit[1])
        if self.sit[1] - self.sit[0] > SIT_CHUNK:  # save in pieces, in case of a crash
            end = self.sit[1]
            self.end_sitting()
            self.sit = [end, end]
        self.trial_step(last)

    async def sitting_loop(self):
        while True:
            await asyncio.sleep(60)
            with self.keep_going():
                if not self.active():
                    if self.store:
                        self.end_sitting()
                    continue
                idle = await asyncio.to_thread(desktop_idle)
                last = self.last_input(idle)
                if last is not None and self.active():
                    self.seen_active(last)

    # ---- break experiment --------------------------------------------------
    def current_trial(self):
        """The newest experiment, its days as {record id: day}, and its state."""
        trials = self.store.all("trial")
        if not trials:
            return None, {}, "none"
        t = trials[-1][1]
        days = {i: d for i, d in self.store.all("trialday") if d["trial"] == t["t"]}
        return t, days, trial.state(t, days.values(), time.time())

    def trial_step(self, last):
        """Called while the computer is in use: open the day, remind, ask for the rating."""
        t, days, state = self.current_trial()
        if state != "running":
            if self.settings["breaks"]:  # reminders the user chose to keep
                self.remind(1, last)
            return
        today = trial.day_key(last)
        rid, d = next(((i, d) for i, d in days.items() if d["day"] == today), (None, None))
        if not d:
            if today <= trial.day_key(t["t"]) and not self.demo:
                return  # starts with the next full day
            if len(days) >= trial.DAYS:
                return
            d = {"trial": t["t"], "day": today, "n": len(days), "arm": t["schedule"][len(days)], "reminders": 0}
            rid = self.store.put("trialday", d)
        if self.remind(d["arm"], last):
            d = {**d, "reminders": d["reminders"] + 1}
            self.store.put("trialday", d, rid)
        hour = time.localtime(last).tm_hour
        if (hour >= t["hour"] or hour < trial.DAY_START) and "pain" not in d and self.asked_day != today:
            self.asked_day = today
            self.note("How did today feel?", "Two taps for your break experiment. Open NeurAiWave, then Strain.")

    def remind(self, arm, last):
        if not trial.should_remind(arm, self.sit_since or last, last, self.last_reminder or 0):
            return False
        self.last_reminder = last
        self.note("Time for a short break", f"You have been sitting for {round((last - self.sit_since) / 60)} minutes. "
                  "Stand up and look away from the screen for 5 minutes.")
        return True

    def note(self, title, body):
        """An ordinary notification. Respects Do Not Disturb."""
        try:
            p = subprocess.Popen(["notify-send", "-a", "NeurAiWave", "-i", "org.neuraiwave.Dashboard", "-h",
                                  "string:desktop-entry:org.neuraiwave.Dashboard", title, body],
                                 stdin=subprocess.DEVNULL, start_new_session=True)
            self.spawn(asyncio.to_thread(p.wait))
        except OSError as e:
            print(f"Could not show a notification: {e}", file=sys.stderr, flush=True)

    def trial_rows(self, days):
        return trial.rows(days.values(), [w for _, w in self.store.all("window")], [x for _, x in self.store.all("sit")])

    def do_trial(self, _):
        self.need_store()
        t, days, state = self.current_trial()
        out = {"state": state, "total": trial.DAYS, "done": len(days), "breaks": self.settings["breaks"]}
        if state == "running":
            today = trial.day_key(time.time())
            d = next((d for d in days.values() if d["day"] == today), None)
            # Whether today has reminders, and any results so far, are not told on purpose
            out.update(hour=t["hour"], today=bool(d), pain=d and d.get("pain"), tired=d and d.get("tired"),
                       rated=sum("pain" in x for x in days.values()))
        elif state == "finished":
            out["result"] = trial.result(self.trial_rows(days))
        return out

    def do_trial_start(self, q):
        self.need_store()
        if type(q["hour"]) is not int or not 12 <= q["hour"] <= 23:
            raise Refused("Choose an hour between 12 and 23.")
        if self.current_trial()[2] == "running":
            raise Refused("An experiment is already running.")
        self.store.put("trial", {"t": time.time(), "hour": q["hour"], "schedule": trial.schedule()})
        if self.demo:
            self.sit_since = time.time()
            self.trial_step(time.time())
        return {}

    def do_trial_rate(self, q):
        self.need_store()
        if any(type(q[k]) is not int or not 0 <= q[k] <= 10 for k in ("pain", "tired")):
            raise Refused("Choose a number from 0 to 10 for both.")
        _, days, state = self.current_trial()
        today = trial.day_key(time.time())
        rid, d = next(((i, d) for i, d in days.items() if d["day"] == today), (None, None))
        if state != "running" or not d:
            raise Refused("There is no experiment day to rate right now.")
        self.store.put("trialday", {**d, "pain": q["pain"], "tired": q["tired"]}, rid)
        return {}

    def do_trial_stop(self, _):
        self.need_store()
        if self.current_trial()[2] == "running":
            rid, t = self.store.all("trial")[-1]
            self.store.put("trial", {**t, "stopped": True}, rid)
        return {}

    # ---- alerts ----------------------------------------------------------
    def alerts(self):
        return self.store.all("alert")

    def raise_alert(self, run):
        # A check the user started themselves never silences a real one.
        rows = [a for _, a in self.alerts() if not a.get("manual")]
        if rows:
            last = rows[-1]
            if last["answer"] is None:
                if time.time() - last["t"] < UNANSWERED:
                    return
                for i, a in self.alerts():  # nobody saw it: that must not silence this one
                    if a["answer"] is None and not a.get("manual"):
                        self.store.put("alert", {**{k: v for k, v in a.items() if k != "kind"}, "answer": "missed"}, i)
            if last["answer"] in ("signs", "no_signs") and time.time() - last["t"] < SAME_ALERT:
                return
        self.store.put("alert", {"t": time.time(), "start": run[0][0]["t"], "answer": None,
                                 "signs": [], "seen": {f: z for _, ex in run for f, z in ex.items()}})
        if self.settings["popups"]:
            self.notify()

    def open_popup(self):
        title = "Demo: are you feeling OK?" if self.demo else "Are you feeling OK?"
        for cmd in (["notify-send", "-u", "critical", "-a", "NeurAiWave", title,
                     "Your typing changed suddenly. Please do the quick check."],
                    [*launcher(), "emergency"]):
            try:
                p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, start_new_session=True)
                self.spawn(asyncio.to_thread(p.wait))
            except OSError as e:
                print(f"Could not open the alert: {e}", file=sys.stderr, flush=True)

    # ---- explanations ----------------------------------------------------
    def spawn(self, coro):
        task = asyncio.ensure_future(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return task

    def explanation(self):
        rows = self.store.all("explanation")
        return rows[-1][1] if rows else None

    def maybe_explain(self):
        """Explain by itself only when the level changes, to leave the GPU alone."""
        if not self.settings["auto_explain"] or self.explaining or self.model.state() != "ready":
            return
        level = self.trend()["level"]
        last = self.explanation()
        if level in ("watch", "doctor") and (not last or last["level"] != level):
            self.start_explaining()

    def start_explaining(self):
        if self.explaining:
            return
        self.explaining = self.spawn(self.explain())

    async def explain(self):
        trend, store = self.trend(), self.store
        notes = [n for _, n in store.all("note")]
        why = ""
        try:
            if trend["level"] in ("learning", "steady"):
                result = template(trend)  # nothing to explain, so nothing to invent
            else:
                result = await asyncio.to_thread(self.model.explain, trend, notes)
        except ModelError as e:
            result, why = template(trend), str(e)
        except Exception as e:  # the dashboard must always get an answer
            result, why = template(trend), f"unexpected problem: {type(e).__name__}"
        finally:
            self.explaining = None
        if store is self.store:
            store.set_one("explanation", {**result, "fallback": why, "t": time.time(),
                                          "level": trend["level"],
                                          "next_step": LEVEL_TEXT[trend["level"]][1]})

    # ---- requests from the dashboard --------------------------------------
    def need_store(self):
        if not self.store:
            raise Refused("Unlock NeurAiWave first.")

    def do_status(self, _):
        out = {"version": __version__, "state": self.state(), "demo": self.demo, "error": self.error,
               "suggested_number": local_emergency_number(),
               "network_blocked": netlock.is_locked(), "online": netlock.computer_online(),
               "trouble": self.trouble, "pet": self.pet, "model": self.model.state(), "model_name": MODEL_NAME, "explaining": bool(self.explaining)}
        if self.keys.exists():
            try:
                out["key"] = self.keys.info()
            except (OSError, ValueError):
                out["key"] = {"seal": "unknown", "passphrase": False}
        else:
            out["need_passphrase"] = not self.keys.can_seal()
        if not self.store:
            return out
        now_ms = time.monotonic() * 1000
        while self.live and now_ms - self.live[0] > 60_000:
            self.live.popleft()
        today = analysis.day_of(time.time())
        pending = sum(len(w.strokes) for w in self.windowers.values())
        by_day = dict(self.counts()[0])
        by_day[today] = by_day.get(today, 0) + pending
        t = self.trend()
        open_alert = next(({"id": i, **a} for i, a in self.alerts()
                           if a["answer"] is None and not a.get("manual")), None)
        out.update(settings=self.settings, today=by_day[today], total=sum(by_day.values()),
                   last_minute=len(self.live), tags=self.tags_today(),
                   records=len(self.store.records), rejected=self.store.rejected,
                   size=self.store.size(), alert=open_alert, trend=t,
                   level="urgent" if open_alert else t["level"], explanation=self.explanation(),
                   keyboard=self.kbd_names.get(t["keyboard"]),
                   notes=[{"id": i, **n} for i, n in self.store.all("note")][-20:])
        return out

    # ---- desktop pet -------------------------------------------------------
    def do_pet(self, _):
        """Asked about twice a second, so it stays cheap. No results in it, only that there is one."""
        now = time.monotonic()
        out = {**self.pet, "demo": self.demo, "state": self.state(), "trouble": self.trouble, "idle": round(now - self.last_key, 1),
               "rate": sum(t > (now - 5) * 1000 for t in self.live), "explaining": bool(self.explaining),
               "alert": False, "missed": False, "break": False, "unread": False, "today": 0, "number": ""}
        if self.store:
            rows = [a for _, a in self.alerts() if a["answer"] is None and not a.get("manual")]
            level = self.trend()["level"]
            today = analysis.day_of(time.time())
            out.update(alert=any(time.time() - a["t"] < UNANSWERED for a in rows), missed=bool(rows),
                       unread=level in ("watch", "doctor") and self.settings["seen"] != level,
                       number=self.settings["emergency"],
                       today=self.counts()[0].get(today, 0) + sum(len(w.strokes) for w in self.windowers.values()))
            out["break"] = bool(self.last_reminder) and 0 <= time.time() - self.last_reminder < pet.BREAK_SHOWN
        return out

    def do_pet_set(self, q):
        values = q["values"]
        if not isinstance(values, dict) or not all(pet.valid(k, v) for k, v in values.items()):
            raise Refused("The pet cannot do that.")
        self.pet.update(values)
        if self.keys.exists():  # nothing is written before consent
            pet.save(self.pet_path, self.pet)
        self.pet_falls = 0
        self.pet_step()
        return {}

    def do_seen(self, _):
        """The dashboard showed the result, so the pet can put the letter away."""
        self.need_store()
        level = self.trend()["level"]
        if self.settings["seen"] != level:
            self.settings["seen"] = level
            self.save_settings()
        return {}

    def pet_step(self):
        """Keep the pet running while it is wanted. It leaves by itself when it is not."""
        if not self.serving or self.demo or not self.pet["on"] or not self.keys.exists():
            return
        if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            return
        if self.pet_proc:
            code = self.pet_proc.poll()
            if code is None:
                return
            self.pet_falls = self.pet_falls + 1 if code else 0
            self.pet_proc = None
        if self.pet_falls < 3:
            try:
                self.pet_proc = subprocess.Popen([*launcher(), "pet-window"], stdin=subprocess.DEVNULL,
                                                 start_new_session=True)
            except OSError:
                self.pet_falls = 3

    def counts(self):
        """Keystrokes per day, and per (day, hour). Kept until a new window arrives."""
        if self.day_cache is None:
            days, hours = {}, {}
            for _, w in self.store.all("window"):
                t = time.localtime(w["t"])
                d = f"{t.tm_year}-{t.tm_mon:02}-{t.tm_mday:02}"
                days[d] = days.get(d, 0) + w["n"]
                hours[d, t.tm_hour] = hours.get((d, t.tm_hour), 0) + w["n"]
            self.day_cache = days, hours
        return self.day_cache

    def tags_today(self):
        today = analysis.day_of(time.time())
        return {n["text"]: i for i, n in self.store.all("note")
                if n["text"] in TAGS and analysis.day_of(n["t"]) == today}

    def do_activity(self, q):
        """Every day in the range, quiet ones too, and an average weekday-by-hour grid."""
        self.need_store()
        n = q["days"]
        if type(n) is not int or not 1 <= n <= 366:
            raise Refused("Choose between 1 and 366 days.")
        days, hours = self.counts()
        today = dt.date.today()
        span = [(today - dt.timedelta(days=i)) for i in range(n - 1, -1, -1)]
        if days:  # do not draw empty days from before the first use
            span = [d for d in span if d.isoformat() >= min(days)] or [today]
        pending = sum(len(w.strokes) for w in self.windowers.values())
        bars = [[d.isoformat(), days.get(d.isoformat(), 0) + (pending if d == today else 0)] for d in span]
        grid, seen = [[0] * 24 for _ in range(7)], [0] * 7
        for d in span:
            seen[d.weekday()] += 1
            for h in range(24):
                grid[d.weekday()][h] += hours.get((d.isoformat(), h), 0)
        return {"by_day": bars, "grid": [[round(v / max(seen[i], 1)) for v in r] for i, r in enumerate(grid)]}

    def do_day(self, q):
        """One day in plain numbers, next to the person's usual when that is known."""
        self.need_store()
        day = str(q["day"])
        rows = [w for _, w in self.store.all("window") if analysis.day_of(w["t"]) == day]
        measured = [w["f"] for w in rows if w.get("f") and not w.get("skip")]
        usual = {f: i["usual"] for f, i in self.trend()["features"].items()}
        return {"keys": sum(w["n"] for w in rows), "stretches": len(measured),
                "measures": {f: [statistics.median(v), usual.get(f)] for f in ("speed", "hold", "fix", "pause")
                             if (v := [m[f] for m in measured if f in m])},
                "notes": [n["text"] for _, n in self.store.all("note") if analysis.day_of(n["t"]) == day]}

    def do_tag(self, q):
        self.need_store()
        if q["text"] not in TAGS:
            raise Refused("Unknown tag.")
        now = self.tags_today().get(q["text"])
        if now is None:
            self.store.put("note", {"t": time.time(), "text": q["text"]})
        else:
            self.store.delete([now])
        return {}

    def do_tap(self, q):
        self.need_store()
        rec = {"t": time.time()}
        for side in ("left", "right"):
            taps, uneven = q[side]
            if type(taps) is not int or not 5 <= taps <= 250 or not 0 <= float(uneven) <= 1000:
                raise Refused("That test did not look complete. Please try again.")
            rec[side] = [taps, round(float(uneven), 1)]
        self.store.put("tap", rec)
        return {}

    def do_taps(self, _):
        self.need_store()
        return {"taps": [r for _, r in self.store.all("tap")][-60:]}

    def do_typing(self, q):
        """Store one quick typing test and judge it. It never feeds the main result."""
        self.need_store()
        try:
            r = quicktest.clean(q["values"])
        except (ValueError, TypeError):
            raise Refused("That test did not look right. Please try again.") from None
        earlier = [t for _, t in self.store.all("typing")][-10:]
        self.store.put("typing", {"t": time.time(), **r})
        return {"judged": quicktest.judge(r, earlier)}

    def do_typings(self, _):
        self.need_store()
        tests = [t for _, t in self.store.all("typing")][-60:]
        return {"tests": tests, "judged": quicktest.judge(tests[-1], tests[-11:-1]) if tests else None}

    def strain_facts(self):
        """Wear and habits, worked out again at most every few minutes."""
        if not self.strain_cache or time.time() - self.strain_cache[0] > 300:
            sits = [x for _, x in self.store.all("sit")]
            if self.sit:
                sits.append({"s": self.sit[0], "e": self.sit[1]})
            self.strain_cache = time.time(), strain.analyse(
                [w for _, w in self.store.all("window")], sits, time.time())
        return self.strain_cache[1]

    def do_strain(self, _):
        self.need_store()
        facts, checks = self.strain_facts(), [c for _, c in self.store.all("checkin")]
        last = checks[-1] if checks else None
        return {**facts, "checks": len(checks), "emergency": self.settings["emergency"], "last": last and last["t"], "last_role": last and last["role"],
                "last_age": last and last["age"], "last_hours": last and last["hours"],
                "judged": last and checkin.judge(last, facts, self.settings["emergency"])}

    def do_checkin(self, q):
        self.need_store()
        try:
            c = checkin.clean(q)
        except (ValueError, TypeError, KeyError):
            raise Refused("Please answer every question.") from None
        self.store.put("checkin", {"t": time.time(), **c})
        return {"judged": checkin.judge(c, self.strain_facts(), self.settings["emergency"])}

    def do_research(self, q):
        """Files for a study. Only after the person agrees, and never for minors."""
        self.need_store()
        if q.get("agree") is not True:
            raise Refused("Please agree first.")
        checks = [c for _, c in self.store.all("checkin")]
        if not checks:
            raise Refused("Do the work strain check first, so the file has answers in it.")
        if any(c["age"] == checkin.AGES[0] for c in checks):
            raise Refused("Study files are only for people aged 18 or over.")
        if not self.settings.get("participant"):
            self.settings["participant"] = "P" + secrets.token_hex(5)
            self.save_settings()
        pid = self.settings["participant"]
        trials = []
        for n, (_, t) in enumerate(self.store.all("trial"), 1):
            days = {i: d for i, d in self.store.all("trialday") if d["trial"] == t["t"]}
            state = trial.state(t, days.values(), time.time())
            if state != "running":  # a running one would give its hidden results away
                trials.append((n, state, self.trial_rows(days)))
        return {"participant": pid, "files": research.build(
            pid, [w for _, w in self.store.all("window")], [x for _, x in self.store.all("sit")], checks,
            [t for _, t in self.store.all("typing")], time.localtime, trials)}

    def do_backup(self, q):
        self.need_store()
        self.flush_windows(False)
        backup.write(str(q["path"]), q.get("passphrase"), list(self.store.records.values()))
        self.settings["backup"] = time.time()
        self.save_settings()
        return {}

    def do_restore(self, q):
        self.need_store()
        records = backup.read(str(q["path"]), q.get("passphrase"))
        good = [r for r in records if backup.usable(r)]
        if not good:
            raise Refused("Nothing in that backup can be used.")
        self.store.replace_all(good)
        self.settings = {**DEFAULTS, **self.store.one("settings", {}), "consent": True,
                         "backup": os.path.getmtime(str(q["path"]))}
        self.save_settings()
        self.reset_live()
        self.acute = analysis.AcuteDetector(self.windows())
        return {"records": len(good), "skipped": len(records) - len(good)}

    def series(self):
        days = analysis.daily(self.windows())
        kbd = self.trend()["keyboard"] or max(days, key=lambda k: len(days[k]), default=None)
        rows = days.get(kbd, {})
        return {f: [[d, v[f]] for d, v in rows.items() if f in v][-120:] for f in FEATURES}

    def do_series(self, _):
        self.need_store()
        return {"series": self.series()}

    def do_consent(self, q):
        if self.keys.exists():
            raise Refused("NeurAiWave is already set up.")
        number = q.get("emergency") or local_emergency_number()
        self.check_number(number)
        words = q.get("passphrase") or None
        self.keys.create(words)
        self.open_store(words)
        self.settings.update(consent=True, emergency=number)
        self.save_settings()
        return {}

    @staticmethod
    def check_number(v):
        if not (isinstance(v, str) and v.isascii() and v.isdigit() and 2 <= len(v) <= 15):
            raise Refused("The emergency number must be digits only.")

    def do_unlock(self, q):
        if not self.store:
            self.open_store(q.get("passphrase") or None)
        return {}

    def do_lock(self, _):
        self.need_store()
        if not self.keys.info()["passphrase"]:
            raise Refused("Set a passphrase first.")
        self.flush_windows(False)
        self.store.close()
        self.store = None
        self.disconnect()
        self.reset_live()
        return {}

    def do_passphrase(self, q):
        self.need_store()
        self.keys.change_passphrase(q.get("old") or None, q.get("new") or None)
        return {}

    def do_pause(self, q):
        self.need_store()
        self.settings["paused"] = bool(q["on"])
        self.save_settings()
        if self.settings["paused"]:
            self.flush_windows(False)
            self.disconnect()
        return {}

    def do_settings(self, q):
        self.need_store()
        for k, v in q["values"].items():
            if k not in EDITABLE or type(v) is not EDITABLE[k]:
                raise Refused(f"'{k}' cannot be set to that.")
            if k == "emergency":
                self.check_number(v)
            if k == "contact" and len(v) > 200:
                raise Refused("Keep the contact under 200 characters.")
            if k == "keep_days" and not 60 <= v <= 3650:
                raise Refused("Keep between 60 days and 10 years.")
        self.settings.update(q["values"])
        self.save_settings()
        self.apply_retention()
        self.trend_cache = self.day_cache = None
        return {}

    def do_expiring(self, q):
        """How many records a shorter time would delete, so the window can ask first."""
        self.need_store()
        if type(q["keep_days"]) is not int or not 60 <= q["keep_days"] <= 3650:
            raise Refused("Keep between 60 days and 10 years.")
        return {"records": len(self.expired(q["keep_days"]))}

    def do_note(self, q):
        self.need_store()
        text = str(q["text"]).strip()[:500]
        if not text:
            raise Refused("Write something first.")
        self.store.put("note", {"t": time.time(), "text": text})
        return {}

    def do_delete_note(self, q):
        self.need_store()
        if self.store.records.get(q["id"], {}).get("kind") == "note":
            self.store.delete([q["id"]])
        return {}

    def do_explain(self, _):
        self.need_store()
        self.start_explaining()
        return {}

    def do_checkup(self, _):
        """The user asked for the stroke-sign check themselves."""
        self.need_store()
        for i, a in self.alerts():
            if a["answer"] is None:
                return {"id": i}
        return {"id": self.store.put("alert", {"t": time.time(), "start": time.time(),
                                               "answer": None, "signs": [], "seen": {},
                                               "manual": True})}

    def do_answer(self, q):
        self.need_store()
        a = self.store.records.get(q["id"])
        if not a or a["kind"] != "alert" or q["answer"] not in ANSWERS:
            raise Refused("That check is no longer open.")
        a = {k: v for k, v in a.items() if k != "kind"}
        a.update(answer=q["answer"], signs=[str(s) for s in q.get("signs", [])][:10])
        self.store.put("alert", a, q["id"])
        if q["answer"] == "other_person":  # not this person's typing: leave it out
            for i, w in self.store.all("window"):
                if w["t"] >= a["start"] - 120:
                    self.store.put("window", {**{k: v for k, v in w.items() if k != "kind"}, "skip": 1}, i)
            self.trend_cache = None
            self.acute = analysis.AcuteDetector(self.windows())
        return {}

    def do_new_baseline(self, _):
        self.need_store()
        self.settings["since"] = time.time()
        self.save_settings()
        self.trend_cache = None
        self.acute = analysis.AcuteDetector([])
        return {}

    def do_report(self, _):
        self.need_store()
        return {"html": report.build(self.trend(), self.series(), [n for _, n in self.store.all("note")],
                                     [a for _, a in self.alerts() if a["answer"] != "closed"], self.demo,
                                     [r for _, r in self.store.all("tap")][-10:],
                                     [r for _, r in self.store.all("typing")][-10:],
                                     self.do_strain({}), self.do_trial({}).get("result"))}

    def do_delete_all(self, q):
        if q.get("sure") != "delete":
            raise Refused("Not confirmed.")
        self.disconnect()
        if self.store:
            self.store.close()
        self.store = None
        # Without the key the records are unreadable, so the key goes first.
        for p in (self.keys.path, self.keys.path + ".new", self.pet_path, self.db_path, self.db_path + "-journal"):
            if os.path.exists(p):
                with open(p, "r+b") as f:
                    f.write(os.urandom(min(os.path.getsize(p), 1 << 20)))
                    f.flush()
                    os.fsync(f.fileno())
                os.unlink(p)
        self.error = ""
        self.reset_live()
        return {}

    def do_demo_sudden(self, _):
        if not self.demo:
            raise Refused("Only in demo mode.")
        self.need_store()
        rng = random.Random()
        for i in range(analysis.ACUTE_RUN):
            s = sim.strokes(sim.ACUTE, rng, 200)
            self.add_window({"t": time.time() - 300 + 100 * i, "k": "sim", "n": len(s), "f": measure(s)})
        return {}

    def handle(self, line):
        try:
            q = json.loads(line)
            fn = getattr(self, "do_" + str(q["do"]), None)
            if not fn:
                raise Refused("Unknown request.")
            return {"ok": True, **fn(q)}
        except (Refused, keys.SealError, WrongKey, backup.BackupError) as e:
            return {"ok": False, "error": str(e)}
        except (KeyError, ValueError, TypeError) as e:
            return {"ok": False, "error": f"Bad request: {type(e).__name__}"}
        except (sqlite3.Error, OSError) as e:
            return {"ok": False, "error": f"Your data could not be read or saved: {e}"}
        except Exception as e:
            return {"ok": False, "error": f"Something went wrong: {type(e).__name__}"}

    # ---- loops -----------------------------------------------------------
    def disconnect(self):
        if self.writer:
            self.writer.close()
            self.writer = None
        self.capture_state = "off"

    @contextlib.contextmanager
    def keep_going(self):
        """One failure, such as a full disk, must not silently end recording. Say so and carry on."""
        try:
            yield
            return
        except (sqlite3.Error, OSError):
            now = "Typing cannot be saved. The disk may be full."
        except Exception as e:
            now = f"Something went wrong while recording ({type(e).__name__}). See the agent's log."
        if now != self.trouble:
            print(now, file=sys.stderr, flush=True)
        self.trouble = now

    async def client(self, reader, writer):
        sock = writer.get_extra_info("socket")
        uid = struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1]
        try:
            while uid == os.getuid() and (line := await reader.readline()):
                writer.write((json.dumps(self.handle(line)) + "\n").encode())
                await writer.drain()
        except (OSError, ValueError):
            pass
        finally:
            writer.close()

    async def capture_loop(self):
        while True:
            if self.active():
                try:
                    reader, self.writer = await asyncio.open_unix_connection(self.capture)
                    self.capture_state = "on"
                    while self.active() and (line := await reader.readline()):
                        m = json.loads(line)
                        if m.get("type") == "kbd":
                            self.kbd_names[m["id"]] = m["name"]
                        elif self.active():
                            with self.keep_going():
                                self.stroke(m)
                except (OSError, ValueError, KeyError, AttributeError, TypeError):
                    pass
                self.disconnect()
            await asyncio.sleep(1)

    async def demo_loop(self):
        rng = random.Random()
        self.capture_state = "on"
        self.kbd_names["sim"] = "Demo keyboard"
        while True:
            base = time.monotonic() * 1000
            for s in sim.strokes(sim.blend(sim.USUAL, sim.MOTOR, .6), rng, 300, base):
                await asyncio.sleep(max(0, (s["p"] + s["h"]) / 1000 - time.monotonic()))
                while not self.active():
                    await asyncio.sleep(.5)
                self.capture_state = "on"
                self.stroke(s)

    async def tick(self):
        while True:
            await asyncio.sleep(5)
            with self.keep_going():
                self.pet_step()
                if self.store:
                    self.flush_windows()
                    if time.time() - self.pruned > 86400:
                        self.apply_retention()
                        self.trend_cache = self.day_cache = None

    async def serve(self, path):
        if os.path.exists(path):
            try:
                _, w = await asyncio.open_unix_connection(path)
                w.close()
                sys.exit("NeurAiWave is already running.")
            except OSError:
                os.unlink(path)
        server = await asyncio.start_unix_server(self.client, path, limit=1 << 20)
        os.chmod(path, 0o600)
        stop = asyncio.Event()
        for s in (signal.SIGTERM, signal.SIGINT):
            asyncio.get_running_loop().add_signal_handler(s, stop.set)
        self.spawn(self.demo_loop() if self.demo else self.capture_loop())
        self.spawn(self.tick())
        if not self.demo:
            self.spawn(self.sitting_loop())
        self.serving = True
        print("NeurAiWave agent is ready. Network: blocked.", flush=True)
        await stop.wait()
        if self.pet_proc and self.pet_proc.poll() is None:
            self.pet_proc.terminate()
        self.model.stop()
        if self.store:
            with self.keep_going():
                self.flush_windows(False)
                self.end_sitting()
            self.store.close()
        server.close()
        with contextlib.suppress(FileNotFoundError):  # Python 3.13 and newer already removed it
            os.unlink(path)
        os._exit(0)  # do not wait for a model answer nobody will read


def desktop_idle():
    """Seconds since any input, from the desktop. None where the desktop does not say (not GNOME)."""
    try:
        p = subprocess.run(["busctl", "--user", "call", "org.gnome.Mutter.IdleMonitor",
                            "/org/gnome/Mutter/IdleMonitor/Core", "org.gnome.Mutter.IdleMonitor", "GetIdletime"],
                           capture_output=True, text=True, timeout=5)
        return int(p.stdout.split()[1]) / 1000
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def load_demo(agent):
    agent.do_consent({})
    rng = random.Random(11)
    days = [sim.USUAL] * 24 + [sim.blend(sim.USUAL, sim.MOTOR, .75 * min(1, i / 18)) for i in range(36)]
    now = time.time()
    agent.store.put_many("window", sim.history(days[:-14], rng, now - 14 * 86400))
    arms = [1, 0, 0, 1, 0, 1, 1, 0, 1, 0, 0, 1, 0, 1]
    windows, sits = sim.desk_days(sim.blend(sim.USUAL, sim.MOTOR, .7), rng, now, breaks=arms)
    began = now - 15 * 86400
    agent.store.put("trial", {"t": began, "hour": 18, "schedule": arms})
    agent.store.put_many("trialday", [
        {"trial": began, "day": trial.day_key(now - (14 - n) * 86400 - 8 * 3600), "n": n, "arm": a,
         "reminders": 4 * a, "pain": (5, 3)[a] + rng.randint(-1, 1), "tired": (6, 5)[a] + rng.randint(-1, 1)}
        for n, a in enumerate(arms)])
    agent.store.put_many("window", windows)
    agent.store.put_many("sit", sits)
    answers = dict.fromkeys(checkin.IDS, 0)
    answers.update(thumb_tingle=2, night_hand=1, weak_grip=1, dry_eyes=2, blur=1, neck=2, tired=1)
    agent.store.put("checkin", {"t": now - 3 * 86400, "role": "developer", "age": "30 to 44",
                                "hours": "8 to 12 hours", "answers": answers, "flags": []})
    agent.store.put_many("tap", [{"t": time.time() - (40 - 5 * i) * 86400,
                                  "left": [round(58 - 1.6 * i + rng.gauss(0, 1)), round(22 + 1.5 * i, 1)],
                                  "right": [round(64 - .3 * i + rng.gauss(0, 1)), round(18 + .2 * i, 1)]}
                                 for i in range(8)])
    agent.store.put_many("typing", [{"t": time.time() - (36 - 7 * i) * 86400, "wpm": 47 - 1.2 * i,
                                     "hold": 108 + 6.5 * i, "fix": 5.5 + .3 * i, "errors": 1.1, "rhythm": .5,
                                     "asym": .02 + .03 * i} for i in range(5)])
    agent.store.put("note", {"t": time.time() - 9 * 86400, "text": "Started using a new chair"})
    agent.trend_cache = agent.day_cache = None
    agent.acute = analysis.AcuteDetector(agent.windows())


def main():
    netlock.engage()
    netlock.protect_memory()
    agent = Agent(paths.data_dir(), paths.run_dir(), demo=paths.DEMO,
                  sealer=keys.MemorySealer() if paths.DEMO else None)
    if paths.DEMO and not agent.keys.exists():
        load_demo(agent)
    asyncio.run(agent.serve(paths.agent_socket()))
