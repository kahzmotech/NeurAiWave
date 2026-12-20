#!/usr/bin/python3
"""Makes the pictures in docs/images from the demo, which shows an invented person.

    gtk4-broadwayd :5 &
    GDK_BACKEND=broadway BROADWAY_DISPLAY=:5 tools/screenshots.py
"""
import os
import pathlib
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
PAGES = ("overview", "trends", "health", "strain", "privacy")


def save(window, path):
    from gi.repository import Graphene, Gsk, Gtk
    w, h = window.get_width(), window.get_height()
    snap = Gtk.Snapshot()
    Gtk.WidgetPaintable.new(window).snapshot(snap, w, h)
    node = snap.to_node()
    if not node:  # not drawn yet
        return False
    renderer = Gsk.CairoRenderer()
    renderer.realize_for_display(window.get_display())
    renderer.render_texture(node, Graphene.Rect().init(0, 0, w, h)).save_to_png(str(path))
    renderer.unrealize()
    return True


def main():
    with tempfile.TemporaryDirectory() as d:
        os.environ.update(NEURAIWAVE_DEMO="1", NEURAIWAVE_RUN=d + "/run", NEURAIWAVE_DATA=d + "/data")
        agent = subprocess.Popen([sys.executable, "-I", ROOT / "run.py", "agent"])
        try:
            while not os.path.exists(d + "/run/agent.sock") and agent.poll() is None:
                time.sleep(.1)
            from neuraiwave import netlock
            from neuraiwave.ui import app
            netlock.engage()  # as the real dashboard does, so the Privacy page tells the truth
            from gi.repository import Adw, Gdk, GLib, Gtk
            loop = GLib.MainContext.default()

            def settle(seconds):
                end = time.monotonic() + seconds
                while time.monotonic() < end:
                    loop.iteration(False)
                    time.sleep(.005)

            def shoot(application):
                Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
                css = Gtk.CssProvider()
                css.load_from_string(app.CSS)
                Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 800)
                window = app.Window(application)
                window.present()
                for name in PAGES:
                    window.stack.set_visible_child_name(name)
                    settle(1.5)
                    for _ in range(20):
                        if save(window, ROOT / "docs/images" / f"{name}.png"):
                            print(name, flush=True)
                            break
                        window.queue_draw()
                        settle(.3)
                    else:
                        print(f"{name} could not be drawn", file=sys.stderr)
                application.quit()
            application = Adw.Application(application_id="org.neuraiwave.Screenshots")
            application.connect("activate", shoot)
            application.run([])
        finally:
            agent.terminate()
            agent.wait(10)


main()
