"""Full-screen stroke-sign check. Works even if the agent has stopped."""
import sys
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

from .. import netlock, paths  # noqa: E402
from ..agent import local_emergency_number  # noqa: E402
from ..client import AgentError, ask  # noqa: E402
from ..patterns import SIGNS  # noqa: E402

WAIT = 60
CSS = """
window.call { background: #b3261e; color: #ffffff; }
button.help, button.help:hover { background: #b3261e; color: #ffffff; }
window.call button.plain { background: #ffffff; color: #8c1d18; }
.huge { font-size: 64px; font-weight: 800; }
.title { font-size: 34px; font-weight: 700; }
.body { font-size: 18px; }
.sign { font-size: 18px; padding: 10px; }
.big { font-size: 18px; padding: 12px 26px; }
"""


def label(text, *classes, **kw):
    return Gtk.Label(label=text, wrap=True, justify=Gtk.Justification.CENTER,
                     css_classes=list(classes), **kw)


def button(text, fn, *classes):
    b = Gtk.Button(label=text, css_classes=["big", "pill", *classes])
    b.connect("clicked", lambda _b: fn())
    return b


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="NeurAiWave check", default_width=900, default_height=760)
        self.alert, self.number, self.contact, self.demo = None, local_emergency_number(), "", False
        self.left, self.answered = WAIT, False
        try:
            s = ask("status", timeout=5)
            self.demo = s["demo"]
            if "settings" in s:
                self.number = s["settings"]["emergency"] or self.number
                self.contact = s["settings"]["contact"]
                self.alert = s["alert"] or {"id": ask("checkup", timeout=5)["id"], "manual": True}
        except AgentError:
            pass
        self.automatic = bool(self.alert and not self.alert.get("manual"))
        self.signs = {}
        self.connect("close-request", self.on_close)
        self.first_page()
        if self.automatic:
            self.fullscreen()
            Gdk.Display.get_default().beep()
            GLib.timeout_add_seconds(1, self.countdown)

    def show_page(self, *rows):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, valign=Gtk.Align.CENTER,
                      margin_top=24, margin_bottom=24, margin_start=24, margin_end=24)
        if self.demo:
            box.append(label("DEMO: this is not a real alert", "heading"))
        for r in rows:
            box.append(r)
        self.set_content(Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=760)))

    def first_page(self):
        when = time.strftime("%H:%M", time.localtime(self.alert["start"])) if self.automatic else ""
        signs = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for key, text in SIGNS.items():
            c = Gtk.CheckButton(css_classes=["sign"])
            c.set_child(Gtk.Label(label=text, wrap=True, xalign=0, margin_start=8))
            c.update_property([Gtk.AccessibleProperty.LABEL], [text])
            c.connect("toggled", lambda *_: self.touched())
            self.signs[key] = c
            signs.append(c)
        self.timer = label("", "body")
        row = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, homogeneous=True)
        row.append(button("None of these", self.none))
        row.append(button("I need help now", self.call, "help"))
        rows = [label("Are you feeling OK?", "title"),
                label(f"Your typing changed suddenly at about {when}. Check for these signs. "
                      "If someone is with you, ask them to look at you." if self.automatic else
                      "Check for these signs of a stroke. If someone is with you, ask them to look at you.",
                      "body"),
                signs, row, self.timer]
        if self.automatic:
            rows.append(button("Someone else was typing", self.other, "flat"))
        self.show_page(*rows)

    def chosen(self):
        return [k for k, c in self.signs.items() if c.get_active()]

    def touched(self):
        if self.chosen():
            self.call()

    def countdown(self):
        if self.answered:
            return False
        self.left -= 1
        if self.left <= 0:
            self.call(unanswered=True)
            return False
        self.timer.set_label(f"No answer in {self.left} seconds shows the emergency number.")
        return True

    def answer(self, what):
        self.answered = True
        if self.alert:
            try:
                ask("answer", id=self.alert["id"], answer=what, signs=self.chosen(), timeout=5)
            except AgentError as e:
                print(e, file=sys.stderr)

    def call(self, unanswered=False):
        signs = [SIGNS[k] for k in self.chosen()]
        if unanswered:
            self.answered = True  # stays open in the dashboard until someone answers
        else:
            self.answer("signs")
        self.add_css_class("call")
        start = time.strftime("%H:%M", time.localtime(self.alert["start"])) if self.automatic else None
        say = "Say: “This may be a stroke.”"
        if start:
            say += f" Typing changed at about {start}."
        if signs:
            say += " Signs: " + "; ".join(s.lower() for s in signs) + "."
        rows = [label("You did not answer. If you feel unwell:" if unanswered else "Get help now", "title"),
                label(f"Call {self.number}", "huge"), label(say, "body"),
                label("Do not drive yourself. Do not eat, drink or take medicine. Unlock the door. "
                      "Call even if the signs have gone away.", "body")]
        if self.contact:
            rows.append(label(f"Then call: {self.contact}", "title"))
        rows.append(label("NeurAiWave is offline by design and cannot call for you.", "body"))
        close = button("I'm OK, close this" if unanswered else "Close", self.finish, "plain")
        close.set_halign(Gtk.Align.CENTER)
        rows.append(close)
        self.unanswered = unanswered
        self.show_page(*rows)
        if self.automatic or unanswered:
            Gdk.Display.get_default().beep()

    unanswered = False

    def finish(self):
        if self.unanswered:
            self.answer("no_signs")
        self.close()

    def none(self):
        self.answer("no_signs")
        close = button("Close", self.close, "suggested-action")
        close.set_halign(Gtk.Align.CENTER)
        self.show_page(
            label("No stroke signs right now", "title"),
            label(f"If any sign appears, or one came and went today, call {self.number} straight away. "
                  "Signs that go away can be a warning of a stroke.", "body"),
            label("For the next hour: stop and rest, stay near other people, and do this check again in "
                  "15 minutes. If you have diabetes, check your blood sugar.", "body"),
            label("If you feel unwell, or typing is still hard later, see a doctor today.", "body"), close)

    def other(self):
        self.answer("other_person")
        self.close()

    def on_close(self, _w):
        if not self.answered and self.alert and not self.automatic:
            self.answer("closed")
        return False


def main():
    netlock.engage()
    app = Adw.Application(application_id="org.neuraiwave.Check" + (".Demo" if paths.DEMO else ""))

    def start(a):
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 800)
        (a.get_active_window() or Window(a)).present()
    app.connect("activate", start)
    app.run([])
