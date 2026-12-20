"""Work strain page: symptom check, typing wear, sitting habits and the study file."""
import io
import time
import zipfile

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from .. import checkin, strain, trial  # noqa: E402
from .charts import Chart  # noqa: E402

WARNING = "May not be accurate. Not a diagnosis."


def text(s="", *classes, **kw):
    return Gtk.Label(label=s, xalign=0, wrap=True, css_classes=list(classes), **kw)


def col(*children, spacing=8, **kw):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing, **kw)
    for c in children:
        b.append(c)
    return b


def fill(box, *children):
    while c := box.get_first_child():
        box.remove(c)
    for c in children:
        box.append(c)


def findings(judged):
    """Widgets for one judged check."""
    tone = {"now": "error", "soon": "warning"}.get(judged["level"])
    out = [text(judged["title"], "title-2", *([tone] if tone else [])), text(judged["step"])]
    if judged["found"]:
        g = Adw.PreferencesGroup(title="What your answers look like",
                                 description="Suggestions only. Open one to see why and what to do.")
        for f in judged["found"]:
            r = Adw.ExpanderRow(title=GLib.markup_escape_text(f["name"]),
                                subtitle=f"{f['area']}. {'Several signs' if f['level'] == 'several' else 'Some signs'}")
            for title, body in (("Your answers", "\n".join(f["why"])),
                                ("Measured by NeurAiWave", "\n".join(f["measured"])),
                                ("Try first", f["try"]), ("When to see a doctor", f["doctor"])):
                if body:
                    r.add_row(Adw.ActionRow(title=title, subtitle=GLib.markup_escape_text(body)))
            g.add(r)
        out.append(g)
    if judged["level"] not in ("now", "soon"):
        out.append(text("For your kind of work: " + judged["role_tip"]))
    return out


def notes():
    return col(*(text("•  " + n) for n in checkin.NOTES), spacing=6)


class CheckDialog(Adw.Dialog):
    """All questions on one page. Nothing is answered in advance."""

    def __init__(self, save, last):
        super().__init__(title="Work strain check", content_width=640, content_height=720)
        self.save, self.answers, self.urgent = save, {}, None
        self.number = last.get("emergency", "your emergency number")
        self.page = col(spacing=20, margin_top=12, margin_bottom=24, margin_start=20, margin_end=20)
        view = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=self.page, vexpand=True,
                                                          hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.view = view
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)

        you = Adw.PreferencesGroup(title="About you")
        self.picks = {}
        for key, title, options, old in (
                ("role", "What you mostly do", [v[0] for v in checkin.ROLES.values()],
                 last.get("last_role") and list(checkin.ROLES).index(last["last_role"])),
                ("age", "Age", checkin.AGES, last.get("last_age") and checkin.AGES.index(last["last_age"])),
                ("hours", "Screen time on a usual day", checkin.HOURS,
                 last.get("last_hours") and checkin.HOURS.index(last["last_hours"]))):
            r = Adw.ComboRow(title=title, model=Gtk.StringList.new(["Choose…", *options]))
            r.set_selected(0 if old is None else old + 1)
            r.connect("notify::selected", self.count)
            self.picks[key] = r
            you.add(r)
        first = Adw.PreferencesGroup(title="Right now", description="Tick any that are true. Leave the rest empty.")
        self.flags = {}
        for key, (_, words) in checkin.FLAGS.items():
            box = Gtk.CheckButton(valign=Gtk.Align.CENTER)
            r = Adw.ActionRow(title=words, activatable_widget=box, title_lines=0)
            r.add_prefix(box)
            self.flags[key] = box
            first.add(r)
        fill(self.page, text("Takes about 2 minutes. Think about the past 4 weeks. " + WARNING), first, you)
        for title, questions in checkin.QUESTIONS.items():
            card = col(text(title, "heading"), spacing=14, css_classes=["card", "pad"])
            for key, words in questions.items():
                card.append(col(text(words), self.choices(key, words), spacing=6))
            self.page.append(card)
        self.send = Gtk.Button(css_classes=["suggested-action", "pill"], halign=Gtk.Align.CENTER, margin_top=8,
                               margin_bottom=12)
        self.send.connect("clicked", self.finish)
        view.add_bottom_bar(self.send)
        for box in self.flags.values():
            box.connect("toggled", self.count)
        self.count()

    def choices(self, key, words):
        box = Gtk.Box(css_classes=["linked"], homogeneous=True)
        group = None
        for i, name in enumerate(checkin.CHOICES):
            b = Gtk.ToggleButton(label=name, css_classes=["choice"])
            b.update_property([Gtk.AccessibleProperty.LABEL], [f"{words}: {name}"])
            if group:
                b.set_group(group)
            group = group or b
            b.connect("toggled", self.picked, key, i)
            box.append(b)
        return box

    def picked(self, b, key, i):
        if b.get_active():
            self.answers[key] = i
            self.count()

    def count(self, *_):
        left = len(checkin.IDS) - len(self.answers) + sum(r.get_selected() == 0 for r in self.picks.values())
        self.send.set_sensitive(not left)
        self.send.set_label(f"{left} left to answer" if left else "Show my result")
        flags = [k for k, b in self.flags.items() if b.get_active()]
        if any(checkin.FLAGS[k][0] == "now" for k in flags) and not self.urgent:
            # Do not make someone finish a form during an emergency
            self.urgent = Adw.Banner(title=f"This can be an emergency. Call {self.number} now. Do not finish this form.",
                                     revealed=True)
            self.view.add_top_bar(self.urgent)
        elif self.urgent:
            self.urgent.set_revealed(any(checkin.FLAGS[k][0] == "now" for k in flags))

    def finish(self, _b):
        pick = {k: r.get_selected() - 1 for k, r in self.picks.items()}
        judged = self.save(role=list(checkin.ROLES)[pick["role"]], age=checkin.AGES[pick["age"]],
                           hours=checkin.HOURS[pick["hours"]], answers=self.answers,
                           flags=[k for k, b in self.flags.items() if b.get_active()])
        if judged:
            self.send.set_visible(False)
            fill(self.page, *findings(judged), text("How far to trust this", "heading"), notes())


class TrialCard(Gtk.Box):
    """Break experiment: start, rate each day, read the result at the end."""

    def __init__(self, win, button):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12, css_classes=["card", "pad"])
        self.win, self.button, self.shown = win, button, None

    def fill(self):
        from ..client import AgentError, ask
        try:
            d = ask("trial")
        except AgentError:
            return
        if d == self.shown:  # do not wipe a rating someone is about to save
            return
        self.shown = d
        top = Gtk.Box(spacing=10)
        top.append(text("Break experiment", "heading", hexpand=True))
        top.append(self.button("Stop…", self.stop) if d["state"] == "running" else
                   self.button("Start again" if d["state"] == "finished" else "Start", self.start))
        fill(self, top, *getattr(self, "show_" + d["state"])(d))
        if d["state"] != "running":  # during an experiment the schedule decides
            keep = Adw.SwitchRow(title="Break reminders every day", active=d["breaks"],
                                 subtitle="Suggests a 5 minute break after 45 minutes of sitting")
            keep.connect("notify::active", lambda r, _: self.win.ask(
                "settings", "Saved", values={"breaks": r.get_active()}))
            g = Adw.PreferencesGroup()
            g.add(keep)
            self.append(g)

    def show_none(self, _d):
        return [text(f"Do breaks help you? Over {trial.DAYS} days of computer use, a coin toss picks the days with break "
                     "reminders. You rate how each day felt, and the app compares them at the end.", "dim-label")]

    def show_stopped(self, d):
        return [text("You stopped the last experiment early, so it has no result.", "dim-label"), *self.show_none(d)]

    def show_running(self, d):
        bar = Gtk.ProgressBar(fraction=d["done"] / d["total"])
        out = [text(f"Day {d['done']} of {d['total']}, {d['rated']} rated." if d["done"] else
                    "Starts with your next day at the computer."), bar]
        if d["today"]:
            if d["pain"] is None:
                out.append(text("Rate today near the end of your work.", "dim-label"))
            else:
                out.append(text("Today is rated. You can still change it until the day ends.", "dim-label"))
            self.rating = {}
            self.save_button = self.button("Save today's rating", self.rate, "suggested-action")
            self.save_button.set_halign(Gtk.Align.START)
            out += [self.scale("pain", "Discomfort today in your hands, neck, back or eyes", "none", "worst", d["pain"]),
                    self.scale("tired", "How tired you feel", "not at all", "exhausted", d["tired"]), self.save_button]
            self.save_button.set_sensitive(False)
        out.append(text("Results and the choice of days stay hidden until the end, because knowing them would change "
                        "the result.", "dim-label", "caption"))
        return out

    def scale(self, key, words, low, high, old):
        box = Gtk.Box(css_classes=["linked"], homogeneous=True)
        group = None
        for i in range(11):
            b = Gtk.ToggleButton(label=str(i), css_classes=["choice", "number"])
            b.update_property([Gtk.AccessibleProperty.LABEL], [f"{words}: {i} out of 10"])
            if group:
                b.set_group(group)
            group = group or b
            b.connect("toggled", self.picked, key, i)
            b.set_active(i == old)
            box.append(b)
        return col(text(f"{words} (0 {low}, 10 {high})"), box, spacing=6)

    def picked(self, b, key, i):
        if b.get_active():
            self.rating[key] = i
            self.save_button.set_sensitive(len(self.rating) == 2)

    def rate(self):
        if self.win.ask("trial_rate", "Rating saved", **self.rating) is not None:
            self.fill()

    def show_finished(self, d):
        r = d["result"]
        g = Adw.PreferencesGroup()
        for key, (name, unit, _) in trial.OUTCOMES.items():
            o = r["outcomes"][key]
            if o["on"] is None or o["off"] is None:
                continue
            unit = unit if unit == "%" else " " + unit
            g.add(Adw.ActionRow(title=name + (" (main measure)" if key == "pain" else ""), subtitle=(
                f"With reminders {o['on']:g}{unit}, without {o['off']:g}{unit}. "
                f"From {o['n_on']} and {o['n_off']} days.")))
        more = Gtk.Expander(label="How far to trust this", child=col(*(text("•  " + n) for n in trial.NOTES), spacing=6))
        more.get_child().set_margin_top(8)
        return [text(r["title"], "title-2"), text(r["text"]), text(r["followed"], "dim-label", visible=bool(r["followed"])),
                g, more]

    def start(self):
        hour = Adw.ComboRow(title="Ask me how the day felt at",
                            model=Gtk.StringList.new([f"{h}:00" for h in range(12, 24)]))
        hour.set_selected(6)
        group = Adw.PreferencesGroup()
        group.add(hour)
        d = Adw.AlertDialog(heading="Start the break experiment?", extra_child=group, body=(
            f"It takes {trial.DAYS} days of computer use, starting with your next one.\n\n"
            "On reminder days, a notification suggests a 5 minute break after 45 minutes of sitting. On the other days, "
            "work as you normally do.\n\nEvery day you give two ratings. Please do not judge early whether it works."
            + ("\n\nThis replaces the last result on this page." if self.shown["state"] == "finished" else "")))
        d.add_response("no", "Cancel")
        d.add_response("yes", "Start")
        d.set_response_appearance("yes", Adw.ResponseAppearance.SUGGESTED)

        def answer(_d, r):
            if r == "yes" and self.win.ask("trial_start", "Experiment started", hour=12 + hour.get_selected()) is not None:
                self.fill()
        d.connect("response", answer)
        d.present(self.win)

    def stop(self):
        d = Adw.AlertDialog(heading="Stop the experiment?", body="You will not get a result, and it cannot be continued.")
        d.add_response("no", "Keep going")
        d.add_response("yes", "Stop")
        d.set_response_appearance("yes", Adw.ResponseAppearance.DESTRUCTIVE)

        def answer(_d, r):
            if r == "yes" and self.win.ask("trial_stop", "Experiment stopped") is not None:
                self.fill()
        d.connect("response", answer)
        d.present(self.win)


class StrainPage:
    """Holds the widgets. The window supplies ask() and toast()."""

    def __init__(self, win, tile, flow, button, row):
        self.win, self.data = win, {}
        top = Gtk.Box(spacing=10)
        top.append(text("Work strain check", "heading", hexpand=True))
        top.append(button("Start the check", self.start, "suggested-action"))
        self.result = col(spacing=12)
        more = Gtk.Expander(label="How far to trust this", child=notes())
        more.get_child().set_margin_top(8)
        check = col(top, self.result, more, spacing=12, css_classes=["card", "pad"])
        self.tiles = {k: tile(t) for k, t in (("hours", "Computer time"), ("longest", "Longest sitting"),
                                             ("long_sittings", "Sittings over 1 hour"), ("nights", "Late nights"))}
        self.wear_head, self.wear_text = text("", "heading"), text("", "dim-label")
        self.curve = Chart("line", "% slower", 1, height=150)
        self.back_text = text("", "dim-label")
        wear = col(text("How your typing wears during a sitting", "heading"), self.wear_head, self.wear_text, self.curve,
                   self.back_text, css_classes=["card", "pad"])
        study = Adw.PreferencesGroup(title="For research", description="Nothing is sent. You save a file and decide who "
                                     "gets it. It has no typed text, notes, names or dates.")
        study.add(row("Save a study file", "Check answers, sittings, typing measurements and experiment ratings",
                      button("Save…", self.agree)))
        self.trial = TrialCard(win, button)
        self.children = (check, flow(tuple(self.tiles.values()), 4), wear, self.trial, study)

    def start(self):
        CheckDialog(self.save, self.data).present(self.win)

    def save(self, **answers):
        r = self.win.ask("checkin", **answers)
        self.fill()
        return r and r["judged"]

    def fill(self):
        from ..client import AgentError, ask
        try:
            d = self.data = ask("strain")
        except AgentError:
            return
        if d["judged"]:
            fill(self.result, text(time.strftime("Last check: %-d %b %Y", time.localtime(d["last"])) + ". " + WARNING,
                                   "dim-label"), *findings(d["judged"]))
        else:
            fill(self.result, text("For developers, writers, creators, researchers, gamers and anyone else who sits at a "
                                   "computer. Two minutes of questions about your hands, eyes, neck, back and sleep, "
                                   "joined with what your typing shows. " + WARNING, "dim-label"))
        h = d["habits"]
        for key, value, note in (
                ("hours", h and f"{h['hours']:g} h", "a usual day"),
                ("longest", h and f"{h['longest']} min", "without a 5 minute break"),
                ("long_sittings", h and f"{h['long_sittings']:g}", "a day"),
                ("nights", h and str(h["nights"]), "after midnight, last 14 days")):
            self.tiles[key].set(value or "–", note)
        self.fill_wear(d["wear"], d["recovery"])
        self.trial.fill()

    def fill_wear(self, w, back):
        self.curve.set_visible(len(w["curve"]) > 1)
        self.wear_head.set_visible(w["ready"])
        self.back_text.set_visible(w["ready"])
        if not w["ready"]:
            self.wear_text.set_label(f"{w['sittings']} of {w['needed']} long sittings measured. A sitting counts when you "
                                     "type in its first 20 minutes and again after 40 minutes.")
            return
        self.curve.set_data(w["curve"], label="How much slower you type than in the first 20 minutes")
        self.wear_head.set_label("Your typing gets worse the longer you sit" if w["worn"]
                                 else "No clear wear during long sittings")
        said = [f"{strain.WEAR[f][0].lower()} {w['measures'][f][0]:+.1f}"
                f"{'%' if strain.WEAR[f][1] == '%' else ' per 100 keys'}" for f in (w["worn"] or strain.WEAR)]
        self.wear_text.set_label(f"After 40 minutes, compared with the first 20: {', '.join(said)}. From {w['sittings']} "
                                 "sittings. This can be tiredness, strain or a different kind of work.")
        def pace(x):
            return "about as fast as when you first sat down" if abs(x) < 3 else \
                f"{abs(x):.0f}% {'slower' if x > 0 else 'faster'} than when you first sat down"
        parts = [f"after {name} you typed {pace(v['left'])}" for name, v in
                 (("a 5 to 15 minute break", back["short"]), ("a longer break", back["long"])) if v["left"] is not None]
        self.back_text.set_label("Recovery: " + "; ".join(parts) + "." if parts else
                                 "Recovery after breaks appears here once there are enough breaks to compare.")

    # ---- study file -------------------------------------------------------
    def agree(self):
        tick = Gtk.CheckButton(label="I am 18 or over and I agree to make this file")
        d = Adw.AlertDialog(heading="Save a study file?", extra_child=tick, body=(
            "It holds your check answers, age group, kind of work, and the length, start hour and typing measurements of "
            "each sitting. It also holds typing test results, and the daily ratings of break experiments that have ended. Days are numbered, not dated.\n\nIt is not encrypted, and in a small group "
            "someone might still recognise you. Only give it to a study you trust. You can say no."))
        d.add_response("no", "Cancel")
        d.add_response("yes", "Choose a place")
        d.set_response_enabled("yes", False)
        d.set_response_appearance("yes", Adw.ResponseAppearance.SUGGESTED)
        tick.connect("toggled", lambda b: d.set_response_enabled("yes", b.get_active()))
        d.connect("response", lambda _d, r: r == "yes" and self.export())
        d.present(self.win)

    def export(self):
        r = self.win.ask("research", agree=True)
        if not r:
            return
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as z:
            for name, body in r["files"].items():
                z.writestr(zipfile.ZipInfo(name), body)  # ZipInfo alone carries no real date

        def done(dialog, res):
            try:
                f = dialog.save_finish(res)
            except GLib.Error:
                return
            try:
                f.replace_contents(data.getvalue(), None, False, Gio.FileCreateFlags.PRIVATE, None)
                self.win.toast("Study file saved")
            except GLib.Error as e:
                self.win.toast(f"Not saved: {e.message}")
        Gtk.FileDialog(initial_name=f"neuraiwave-study-{r['participant']}.zip").save(self.win, None, done)
