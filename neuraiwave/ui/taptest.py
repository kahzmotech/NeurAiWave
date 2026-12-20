"""Finger tap test: alternate between two keys for ten seconds with each hand.

The keys are read by this window only and only the count and evenness are kept.
"""
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

from ..features import iqr  # noqa: E402

SECONDS = 10
# Physical keys, so the keyboard language does not matter
HANDS = {"left": ("Left hand", "D", "F", (40, 41)), "right": ("Right hand", "J", "K", (44, 45))}


def score(times):
    """Taps, and how uneven the time between them was in ms."""
    gaps = [1000 * (b - a) for a, b in zip(times, times[1:])]
    return len(times), iqr(gaps) if len(gaps) >= 4 else 0.0


class TapTest(Adw.Dialog):
    def __init__(self, done):
        super().__init__(title="Finger tap test", content_width=460, content_height=400)
        self.done, self.results, self.times, self.last = done, {}, [], None
        self.todo, self.hand, self.timer = list(HANDS), None, 0
        self.page = Adw.StatusPage(vexpand=True)
        self.bar = Gtk.ProgressBar(margin_start=32, margin_end=32, margin_bottom=32)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, focusable=True)
        for w in (Adw.HeaderBar(), self.page, self.bar):
            box.append(w)
        self.set_child(box)
        self.set_focus(box)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)
        self.connect("closed", self.on_closed)
        self.next_hand()

    def next_hand(self):
        self.hand = self.todo.pop(0)
        self.times, self.last = [], None
        name, a, b, _ = HANDS[self.hand]
        self.page.set_title(name)
        self.page.set_description(f"With two fingers, tap {a} and {b} in turn, as fast as you can for "
                                  f"{SECONDS} seconds. The clock starts at your first tap.")
        self.bar.set_fraction(0)

    def on_key(self, _c, val, code, _state):
        if not self.hand:
            return False
        _name, a, b, codes = HANDS[self.hand]
        letter = chr(Gdk.keyval_to_unicode(val) or 32).upper()
        if code in codes:
            code = codes.index(code)
        elif letter in (a, b):  # remapped keyboards
            code = (a, b).index(letter)
        else:
            return False
        if code != self.last:  # only alternating taps count, so holding a key does nothing
            self.last = code
            self.times.append(time.monotonic())
            if len(self.times) == 1:
                self.timer = GLib.timeout_add(100, self.tick)
            self.page.set_title(str(len(self.times)))
        return True

    def tick(self):
        used = time.monotonic() - self.times[0]
        self.bar.set_fraction(min(1, used / SECONDS))
        if used < SECONDS:
            return True
        self.timer = 0
        self.results[self.hand] = score([t for t in self.times if t - self.times[0] <= SECONDS])
        self.hand = None
        if self.todo:
            self.page.set_title("Good")
            self.page.set_description("Now the other hand.")
            self.timer = GLib.timeout_add(1800, self.after_rest)
        else:
            self.done(self.results)
            self.close()
        return False

    def after_rest(self):
        self.timer = 0
        self.next_hand()
        return False

    def on_closed(self, _d):
        self.hand = None
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
