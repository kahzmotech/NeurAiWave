"""One-minute typing test: copy sentences that the app shows.

Typed letters are compared with the shown text in this window and then dropped.
Only the summary numbers are kept.
"""
import random

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

from .. import quicktest  # noqa: E402
from ..capture import classify  # noqa: E402

WARNING = "May not be accurate. Not a diagnosis."


def result_rows(judged):
    g = Adw.PreferencesGroup()
    for name, value, compare in judged["rows"]:
        r = Adw.ActionRow(title=name, subtitle=GLib.markup_escape_text(compare))
        r.add_suffix(Gtk.Label(label=value, css_classes=["heading"]))
        g.add(r)
    return g


def notes_box():
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    b.append(Gtk.Label(label="Please read: how far to trust this", xalign=0, wrap=True, css_classes=["heading"]))
    for n in quicktest.NOTES:
        b.append(Gtk.Label(label="•  " + n, xalign=0, wrap=True))
    return b


class TypeTest(Adw.Dialog):
    def __init__(self, save):
        """save(numbers) stores a finished test and returns its judgement, or None."""
        super().__init__(title="Quick typing test", content_width=620, content_height=560)
        self.save, self.timer = save, 0
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_top=12, margin_bottom=24,
                           margin_start=24, margin_end=24)
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER, child=self.box)
        outer = Adw.ToolbarView(content=scroll)
        outer.add_top_bar(Adw.HeaderBar())
        outer.set_focusable(True)
        self.outer = outer
        self.set_child(outer)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_press)
        keys.connect("key-released", self.on_release)
        self.add_controller(keys)
        self.connect("closed", self.on_closed)
        self.running = False
        self.begin()

    # ---- pages ------------------------------------------------------------
    def put(self, *children):
        while c := self.box.get_first_child():
            self.box.remove(c)
        for c in children:
            self.box.append(c)

    def begin(self, *_):
        self.texts = random.sample(quicktest.SENTENCES, len(quicktest.SENTENCES))
        self.parts, self.typed, self.strokes, self.down = [], "", [], {}
        self.start = None
        self.line = Gtk.Label(xalign=0, wrap=True, css_classes=["title-2"])
        self.next_line = Gtk.Label(xalign=0, wrap=True, css_classes=["dim-label"])
        self.bar = Gtk.ProgressBar()
        self.put(Gtk.Label(label="Copy the text at your normal pace. The minute starts with your first key. Fix "
                                  "mistakes as you usually would. Press Space or Enter for the next sentence.",
                            xalign=0, wrap=True),
                  Gtk.Label(label=WARNING + " Details follow with your result.", xalign=0, wrap=True,
                            css_classes=["dim-label"]),
                  self.bar, self.line, self.next_line)
        self.running = True
        self.set_focus(self.outer)
        self.draw()

    def draw(self):
        shown = self.texts[0]
        out = ""
        for i, ch in enumerate(shown):
            e = GLib.markup_escape_text(ch)
            if i < len(self.typed):
                ok = self.typed[i] == ch
                out += f"<span alpha='50%'>{e}</span>" if ok else \
                    f"<span background='#c01c28' foreground='#ffffff'>{e}</span>"
            elif i == len(self.typed):
                out += f"<span underline='double'>{e}</span>"
            else:
                out += e
        if len(self.typed) >= len(shown):
            out += "  ↵"
        self.line.set_markup(out)
        self.next_line.set_label(self.texts[1] if len(self.texts) > 1 else "")

    # ---- typing -----------------------------------------------------------
    def on_press(self, ctl, val, code, state):
        if not self.running or state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK
                                        | Gdk.ModifierType.SUPER_MASK):
            return False
        cat, hand = classify(code - 8)  # GTK key codes are the kernel's plus 8
        ch = chr(Gdk.keyval_to_unicode(val) or 0)
        back = val == Gdk.KEY_BackSpace
        enter = val in (Gdk.KEY_Return, Gdk.KEY_KP_Enter)
        if not (back or enter or ch.isprintable()):
            return False  # Escape, Tab, Shift and others work as usual
        if code in self.down:
            return True   # a key held down repeats, and that is not typing
        now = ctl.get_current_event_time()
        if self.start is None:
            if back or enter:
                return True
            self.start = GLib.get_monotonic_time()
            self.timer = GLib.timeout_add(100, self.tick)
        shown = self.texts[0]
        if not back and len(self.typed) >= len(shown):
            if enter or ch == " ":
                self.next_sentence()
                self.down[code] = {"p": now}  # so that holding it does not type into the next one
            return True
        if enter:
            return True
        self.typed = self.typed[:-1] if back else self.typed + ch
        stroke = {"p": now, "h": 0, "c": cat, "s": hand}
        self.strokes.append(stroke)
        self.down[code] = stroke
        self.draw()
        return True

    def on_release(self, ctl, _val, code, _state):
        stroke = self.down.pop(code, None)
        if stroke:
            stroke["h"] = ctl.get_current_event_time() - stroke["p"]

    def next_sentence(self):
        self.parts.append((self.texts.pop(0), self.typed, self.strokes))
        self.typed, self.strokes = "", []
        if self.texts:
            self.draw()
        else:
            self.finish()

    def tick(self):
        used = (GLib.get_monotonic_time() - self.start) / 1e6
        self.bar.set_fraction(min(1, used / quicktest.SECONDS))
        if used < quicktest.SECONDS:
            return True
        self.timer = 0
        self.parts.append((self.texts[0], self.typed, self.strokes))
        self.finish()
        return False

    def finish(self):
        self.running = False
        self.stop_timer()
        parts, self.parts, self.typed, self.strokes, self.down = self.parts, [], "", [], {}
        again = Gtk.Button(label="Try again", halign=Gtk.Align.START)
        again.connect("clicked", self.begin)
        try:
            judged = self.save(quicktest.score(parts))
        except quicktest.Incomplete as e:
            judged = None
            why = str(e)
        else:
            why = "The result could not be saved."
        if not judged:
            self.put(Gtk.Label(label="No result", xalign=0, css_classes=["title-2"]),
                      Gtk.Label(label=why, xalign=0, wrap=True), again)
            return
        self.put(Gtk.Label(label=judged["title"], xalign=0, wrap=True, css_classes=["title-2"]),
                  Gtk.Label(label=judged["step"], xalign=0, wrap=True), result_rows(judged), notes_box(), again)

    def stop_timer(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def on_closed(self, _d):
        self.running = False
        self.stop_timer()
