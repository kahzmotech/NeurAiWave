"""The desktop pet's window: small, see-through, above other windows, never in the way.

Wayland lets no ordinary window stay on top or choose its place. X11 does, and
nearly every Wayland desktop runs X11 programs too (Xwayland). So the pet asks for
X11 when it can, and is a plain small window where it cannot.
"""
import ctypes
import ctypes.util
import os
import signal
import subprocess
import sys

if os.environ.get("DISPLAY") and os.environ.get("GDK_BACKEND") != "broadway":
    os.environ["GDK_BACKEND"] = "x11"
os.environ.setdefault("GSK_RENDERER", "cairo")  # tiny pictures: no need to wake the graphics card

import gi  # noqa: E402

for _name, _version in (("Gtk", "4.0"), ("Gdk", "4.0"), ("Gsk", "4.0"), ("Graphene", "1.0")):
    gi.require_version(_name, _version)
from gi.repository import Gdk, Gio, GLib, Graphene, Gsk, Gtk  # noqa: E402

from .. import netlock, paths, pet  # noqa: E402
from ..client import AgentError, NotRunning, ask  # noqa: E402
from ..paths import launcher  # noqa: E402
from . import petart  # noqa: E402

WIDE, ROOM = 230, 124     # space for the bubble, seen through while there is none
EDGE = 16
CSS = """
window.pet { background: none; box-shadow: none; }
.bubble { background: #ffffff; color: #12282b; border: 2px solid #0a5c63; border-radius: 6px;
          padding: 5px 9px; font-size: 12px; font-weight: 600; }
.bubble.alarm { background: #b3261e; color: #ffffff; border-color: #ffffff; font-size: 13px; }
"""


class X11:
    """The few X11 requests GTK 4 no longer offers. Every one is optional: the pet works without."""

    class Message(ctypes.Structure):
        _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                    ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                    ("format", ctypes.c_int), ("data", ctypes.c_long * 5), ("pad", ctypes.c_long * 24)]

    class Rect(ctypes.Structure):
        _fields_ = [("x", ctypes.c_short), ("y", ctypes.c_short), ("w", ctypes.c_ushort), ("h", ctypes.c_ushort)]

    def __init__(self):
        x = self.x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
        self.ext = ctypes.CDLL(ctypes.util.find_library("Xext") or "libXext.so.6")
        ptr, win, num = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int
        x.XOpenDisplay.restype = ptr
        x.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x.XDefaultRootWindow.restype = win
        x.XDefaultRootWindow.argtypes = x.XFlush.argtypes = [ptr]
        x.XInternAtom.restype = win
        x.XInternAtom.argtypes = [ptr, ctypes.c_char_p, num]
        x.XSync.argtypes = [ptr, num]
        x.XFree.argtypes = [ptr]
        x.XMoveWindow.argtypes = [ptr, win, num, num]
        x.XSendEvent.argtypes = [ptr, win, num, ctypes.c_long, ptr]
        x.XChangeProperty.argtypes = [ptr, win, win, win, num, num, ptr, num]
        x.XTranslateCoordinates.argtypes = [ptr, win, win, num, num, ptr, ptr, ptr]
        x.XGetWindowProperty.argtypes = [ptr, win, win, ctypes.c_long, ctypes.c_long, num, win, ptr, ptr, ptr, ptr, ptr]
        self.ext.XShapeCombineRectangles.argtypes = [ptr, win, num, num, num, ptr, num, num, num]
        self.handler = ctypes.CFUNCTYPE(num, ptr, ptr)(lambda *_: 0)
        self.d = x.XOpenDisplay(None)
        if not self.d:
            raise OSError("no X11 display")
        self.root = x.XDefaultRootWindow(self.d)

    def atom(self, name):
        return self.x.XInternAtom(self.d, name.encode(), 0)

    def small_tool(self, win):
        """Before it appears: not an application window, so it stays out of the dock and Alt+Tab."""
        kind = ctypes.c_ulong(self.atom("_NET_WM_WINDOW_TYPE_UTILITY"))
        self.x.XChangeProperty(self.d, win, self.atom("_NET_WM_WINDOW_TYPE"), 4, 32, 0, ctypes.byref(kind), 1)
        self.x.XSync(self.d, 0)

    def never_focus(self, win):
        """A click on the pet must not take the keyboard away from what is being typed in."""
        hints = (ctypes.c_long * 9)(1, 0)  # only the "input" hint, and it says no
        self.x.XChangeProperty(self.d, win, self.atom("WM_HINTS"), self.atom("WM_HINTS"), 32, 0, hints, 9)
        keep = (ctypes.c_ulong * 2)(self.atom("WM_DELETE_WINDOW"), self.atom("_NET_WM_PING"))
        self.x.XChangeProperty(self.d, win, self.atom("WM_PROTOCOLS"), 4, 32, 0, keep, 2)

    def stay_on_top(self, win):
        for name in ("ABOVE", "STICKY", "SKIP_TASKBAR", "SKIP_PAGER"):
            m = self.Message(type=33, send_event=1, window=win, message_type=self.atom("_NET_WM_STATE"), format=32)
            m.data[0], m.data[1], m.data[3] = 1, self.atom("_NET_WM_STATE_" + name), 1
            self.x.XSendEvent(self.d, self.root, 0, 0x180000, ctypes.byref(m))
        self.x.XSync(self.d, 0)

    def move(self, win, x, y):
        self.x.XMoveWindow(self.d, win, x, y)
        self.x.XSync(self.d, 0)

    def where(self, win):
        x, y, child = ctypes.c_int(), ctypes.c_int(), ctypes.c_ulong()
        self.x.XTranslateCoordinates(self.d, win, self.root, 0, 0, ctypes.byref(x), ctypes.byref(y), ctypes.byref(child))
        return x.value, y.value

    def work_area(self):
        """Screen without panels: x, y, width, height. None if the desktop does not say."""
        kind, size, n, left, data = ctypes.c_ulong(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p()
        self.x.XGetWindowProperty(self.d, self.root, self.atom("_NET_WORKAREA"), 0, 4, 0, 6, ctypes.byref(kind),
                                  ctypes.byref(size), ctypes.byref(n), ctypes.byref(left), ctypes.byref(data))
        if not data or n.value < 4:
            return None
        out = tuple(ctypes.cast(data, ctypes.POINTER(ctypes.c_long))[:4])
        self.x.XFree(data)
        return out

    def clickable(self, win, rects):
        """Clicks anywhere else go through to the window below."""
        rows = (self.Rect * len(rects))(*[self.Rect(*r) for r in rects])
        self.ext.XShapeCombineRectangles(self.d, win, 2, 0, 0, rows, len(rects), 0, 0)
        self.x.XSync(self.d, 0)


class Picture(Gtk.Widget):
    def __init__(self):
        super().__init__(halign=Gtk.Align.CENTER, valign=Gtk.Align.END)
        self.size, self.key, self.made, self.texture = 3, None, {}, None

    def show_frame(self, scene, frame):
        key = scene, frame % petart.SCENES[scene][0]
        if key == self.key:
            return
        self.key = key
        if key not in self.made:
            if len(self.made) > 60:
                self.made.clear()
            self.made[key] = Gdk.MemoryTexture.new(petart.W, petart.H, Gdk.MemoryFormat.R8G8B8A8,
                                                   GLib.Bytes.new(petart.draw(*key)), petart.W * 4)
        self.texture = self.made[key]
        self.queue_draw()

    def do_measure(self, way, _for):
        n = self.size * (petart.W if way == Gtk.Orientation.HORIZONTAL else petart.H)
        return n, n, -1, -1

    def do_snapshot(self, snap):
        if self.texture:
            box = Graphene.Rect().init(0, 0, self.size * petart.W, self.size * petart.H)
            snap.append_scaled_texture(self.texture, Gsk.ScalingFilter.NEAREST, box)  # hard square pixels


class Pet(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Nawi", decorated=False, resizable=False, css_classes=["pet"])
        self.s = self.scene = None
        self.text, self.shown, self.frame, self.lost = "", "hover", 0, 0
        self.hover, self.happy, self.news, self.still = False, 0, 0, 0
        self.saved = self.shape = None
        self.x11 = self.xid = None
        try:
            self.x11 = X11() if "X11" in type(self.get_display()).__name__ else None
        except (OSError, AttributeError) as e:
            print(f"The pet cannot stay on top here: {e}", file=sys.stderr)
        self.bubble = Gtk.Label(wrap=True, max_width_chars=28, justify=Gtk.Justification.CENTER, css_classes=["bubble"],
                                valign=Gtk.Align.END, halign=Gtk.Align.CENTER, visible=False)
        self.picture = Picture()
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.END, vexpand=True)
        self.box.append(self.bubble)
        self.box.append(self.picture)
        self.set_child(self.box)
        self.controls()
        self.connect("realize", self.on_realize)
        self.connect("map", self.on_map)
        self.listen()
        self.animate()

    # ---- mouse --------------------------------------------------------------
    def controls(self):
        self.menu = Gtk.Popover(has_arrow=False)
        self.menu.set_parent(self.picture)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.pause = None
        for text, fn in (("Open NeurAiWave", lambda: self.run("dashboard")), ("Check me now", lambda: self.run("emergency")),
                         ("Pause", self.toggle_pause), ("Hide the pet", self.leave)):
            b = Gtk.Button(label=text, css_classes=["flat"])
            b.connect("clicked", lambda _b, f=fn: (self.menu.popdown(), f()))
            self.pause = b if text == "Pause" else self.pause
            box.append(b)
        self.menu.set_child(box)
        # The pet never has the keyboard, and Wayland does not tell it about clicks elsewhere.
        # So the menu closes by itself once the mouse has not moved on it for a while.
        self.moved = 0
        near = Gtk.EventControllerMotion()
        near.connect("motion", lambda *_: setattr(self, "moved", GLib.get_monotonic_time()))
        box.add_controller(near)
        move = Gtk.EventControllerMotion()
        move.connect("enter", lambda *_: self.over(True))
        move.connect("leave", lambda *_: self.over(False))
        self.box.add_controller(move)
        click = Gtk.GestureClick(button=0)
        click.connect("released", self.on_click)
        drag = Gtk.GestureDrag(button=1)
        drag.connect("drag-update", self.on_drag)
        self.box.add_controller(click)
        self.box.add_controller(drag)

    def over(self, on):
        self.hover = on
        self.say()

    def on_click(self, gesture, times, _x, _y):
        if gesture.get_current_button() == 3:
            self.pause.set_label("Record again" if self.s and self.s["state"] == "paused" else "Pause")
            self.open_menu()
        elif self.menu.get_visible():
            self.menu.popdown()
        elif gesture.get_current_button() == 1:
            if self.scene == "emergency":
                self.run("emergency")
            elif times == 2 or self.scene in ("message", "locked", "problem"):
                self.run("dashboard")
            else:
                self.happy, self.frame = 8, 0

    def open_menu(self):
        self.moved = GLib.get_monotonic_time()
        self.menu.popup()
        self.say()

        def watch():
            if not self.menu.get_visible():
                self.say()
                return False
            if GLib.get_monotonic_time() - self.moved > 4_000_000:
                self.hover = False
                self.menu.popdown()
            return True
        GLib.timeout_add(200, watch)

    def on_drag(self, gesture, dx, dy):
        if abs(dx) + abs(dy) < 6:
            return
        _, x, y = gesture.get_start_point()
        gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        at = self.box.compute_point(self, Graphene.Point().init(x, y))[1]
        self.get_surface().begin_move(gesture.get_device(), 1, at.x, at.y, gesture.get_current_event_time())
        gesture.reset()

    def run(self, what):
        p = subprocess.Popen([*launcher(), what], stdin=subprocess.DEVNULL, start_new_session=True)
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid, lambda *_: None)

    def tell(self, do, **args):
        try:
            return ask(do, timeout=5, **args)
        except AgentError:
            return None

    def toggle_pause(self):
        self.tell("pause", on=not (self.s and self.s["state"] == "paused"))

    def leave(self):
        self.tell("pet_set", values={"on": False})
        self.get_application().quit()

    # ---- place ----------------------------------------------------------------
    def on_realize(self, _):
        if self.x11:
            s = self.get_surface()
            self.xid = s.get_xid()
            s.set_user_time(0)  # do not take the keyboard away from what is being typed in
            self.x11.small_tool(self.xid)
            self.x11.never_focus(self.xid)

    def on_map(self, _):
        if self.x11:
            GLib.timeout_add(150, self.settle)

    def settle(self):
        self.x11.never_focus(self.xid)
        self.x11.stay_on_top(self.xid)
        self.place()
        GLib.timeout_add(2000, self.remember)
        return False

    def place(self):
        area = self.x11.work_area()
        s = self.get_surface().get_scale_factor()
        w, h = self.get_width() * s, self.get_height() * s
        x, y = (self.s or {}).get("x"), (self.s or {}).get("y")
        if area:
            right, low = area[0] + area[2] - w, area[1] + area[3] - h
            if x is None or y is None:
                x, y = right - EDGE, low - EDGE
            x, y = max(area[0], min(x, right)), max(area[1] - h + 60, min(y, low))  # back on screen after a monitor is gone
        if x is not None and y is not None:
            self.x11.move(self.xid, x, y)
            self.saved = x, y

    def remember(self):
        """Save the place once it has stopped moving."""
        at = self.x11.where(self.xid)
        self.still = self.still + 1 if at == getattr(self, "seen_at", None) else 0
        self.seen_at = at
        if self.still == 1 and at != self.saved:
            self.saved = at
            self.tell("pet_set", values={"x": at[0], "y": at[1]})
        return True

    def reshape(self):
        if not self.xid or not self.get_mapped():
            return
        s = self.get_surface().get_scale_factor()
        rects = []
        for w in (self.picture, self.bubble):
            if w.get_visible() and w.get_width():
                ok, r = w.compute_bounds(self)
                if ok:
                    rects.append(tuple(round(v * s) for v in (r.get_x(), r.get_y(), r.get_width(), r.get_height())))
        if rects and rects != self.shape:
            self.shape = rects
            self.x11.clickable(self.xid, rects)

    # ---- life -------------------------------------------------------------------
    def listen(self):
        try:
            self.s, self.lost = ask("pet", timeout=5), 0
        except NotRunning:
            self.s, self.lost = None, self.lost + 1
        except AgentError:
            pass
        if self.lost > 20 or self.s and (not self.s["on"] or self.s["state"] == "new"):
            self.get_application().quit()
            return False
        if self.s and (self.s["size"] != self.picture.size or not self.get_size_request()[0] > 0):
            self.picture.size = self.s["size"]
            self.picture.queue_resize()
            self.set_size_request(max(WIDE, petart.W * self.picture.size) if self.x11 else -1,
                                  petart.H * self.picture.size + ROOM if self.x11 else -1)
        name, text, show = pet.scene(self.s)
        if self.s and self.s["demo"] and name == "emergency":
            text = "DEMO, not a real alert\n" + text
        if name != self.scene:
            self.scene, self.frame, self.news = name, 0, GLib.get_monotonic_time()
            self.update_property([Gtk.AccessibleProperty.LABEL], ["Nawi. " + text])
        self.text, self.shown = text, show
        self.say()
        busy = name in ("type", "watch", "emergency")
        GLib.timeout_add(500 if busy else 1000, self.listen)
        return False

    def say(self):
        fresh = GLib.get_monotonic_time() - self.news < pet.NEWS * 1_000_000
        on = self.hover or self.shown == "always" or self.shown == "news" and fresh
        if self.bubble.get_label() != self.text:
            self.bubble.set_label(self.text)
        alarm = self.scene == "emergency"
        if alarm != self.bubble.has_css_class("alarm"):
            (self.bubble.add_css_class if alarm else self.bubble.remove_css_class)("alarm")
        self.bubble.set_visible(on and (alarm or not self.menu.get_visible()))

    def animate(self):
        name = "happy" if self.happy and self.scene != "emergency" else self.scene
        wait = petart.SCENES[name][1]
        if Gtk.Settings.get_default().get_property("gtk-enable-animations"):
            self.picture.show_frame(name, self.frame)
            self.frame += 1
            if name == "type" and self.s:
                wait = pet.pace(wait, self.s["rate"])
        else:
            self.picture.show_frame(name, 10 if name == "emergency" else 0)
            wait = 500
        self.happy = max(0, self.happy - 1)
        self.reshape()
        GLib.timeout_add(wait, self.animate)
        return False


def main():
    netlock.engage()
    netlock.protect_memory()
    app = Gtk.Application(application_id="org.neuraiwave.Pet" + (".Demo" if paths.DEMO else ""),
                          flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def start(a):
        if a.get_active_window():
            return
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 800)
        Pet(a).set_visible(True)
    app.connect("activate", start)
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: os._exit(0))
    app.run([])
