"""Small charts drawn with GTK's own path renderer. Colors follow light and dark mode."""
import datetime as dt
import math

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Graphene, Gsk, Gtk, Pango  # noqa: E402

LIGHT = {"surface": "#ffffff", "ink": "#191919", "soft": "#666666", "grid": "#e6e6e6",
         "band": "#e9e9ec", "series": "#257de0"}
DARK = {"surface": "#363639", "ink": "#efefef", "soft": "#b0b0b0", "grid": "#4c4c52",
        "band": "#57575f", "series": "#338ced"}


def rgba(h, alpha=1.0):
    c = Gdk.RGBA()
    c.parse(h)
    c.alpha = alpha
    return c


def rect(x, y, w, h):
    return Graphene.Rect().init(x, y, w, h)


def point(x, y):
    return Graphene.Point().init(x, y)


def nice_ticks(lo, hi, n=3):
    """Round axis values, and how many decimals they need."""
    raw = ((hi - lo) or 1) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    first = math.ceil(lo / step - 1e-9) * step
    ticks = [first + i * step for i in range(int((hi - first) / step + 1e-9) + 1)]
    digits = next(d for d in range(8) if abs(round(step, d) - step) < step * 1e-6)
    return ticks, digits


def short_day(d):
    """A short date, or the label itself when the axis does not show days."""
    return dt.date.fromisoformat(d).strftime("%-d %b") if d[:4].isdigit() else d


class Chart(Gtk.Widget):
    """kind 'bars' or 'line'. points: [[iso day, value]]. usual: (middle, spread)."""
    __gtype_name__ = "NeurAiWaveChart"

    def __init__(self, kind, unit="", digits=0, height=150):
        super().__init__(hexpand=True, height_request=height, overflow=Gtk.Overflow.HIDDEN,
                         accessible_role=Gtk.AccessibleRole.IMG)
        self.kind, self.unit, self.digits = kind, unit, digits
        self.points, self.usual, self.hover = [], None, None
        self.plot_x = (0, 1)
        self.selected = None
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self.on_motion)
        motion.connect("leave", lambda *_: self.set_hover(None))
        self.add_controller(motion)
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_: self.queue_draw())

    def on_click(self, fn):
        """Call fn(day) when a bar or point is clicked."""
        click = Gtk.GestureClick()

        def pressed(_g, _n, x, _y):
            if self.points:
                self.on_motion(None, x, 0)
                self.select(self.points[self.hover][0])
                fn(self.selected)
        click.connect("pressed", pressed)
        self.add_controller(click)
        self.set_cursor_from_name("pointer")

    def select(self, day):
        self.selected = day
        self.queue_draw()

    def set_data(self, points, usual=None, label=""):
        if (points, usual) != (self.points, self.usual):
            self.points, self.usual = points, usual
            self.queue_draw()
        if points:
            text = f"{label}. Latest: {self.fmt(points[-1][1])} on {short_day(points[-1][0])}."
            if usual:
                text += f" Usual: {self.fmt(usual[0])}."
            self.update_property([Gtk.AccessibleProperty.LABEL], [text])

    def fmt(self, v):
        return f"{v:,.{self.digits}f}" + (f" {self.unit}" if self.unit else "")

    def set_hover(self, i):
        if i != self.hover:
            self.hover = i
            self.queue_draw()

    def on_motion(self, _c, x, _y):
        n = len(self.points)
        if n:
            left, right = self.plot_x
            slot = (right - left) / n if self.kind == "bars" else (right - left) / max(n - 1, 1)
            i = int((x - left) / slot) if self.kind == "bars" else round((x - left) / slot)
            self.set_hover(min(max(i, 0), n - 1))

    def text(self, s, size=9, bold=False):
        lay = self.create_pango_layout(s)
        font = Pango.FontDescription()
        font.set_absolute_size(size * 1.33 * Pango.SCALE)
        if bold:
            font.set_weight(Pango.Weight.SEMIBOLD)
        lay.set_font_description(font)
        return lay, *lay.get_pixel_size()

    @staticmethod
    def put(snap, lay, color, x, y):
        snap.save()
        snap.translate(point(x, y))
        snap.append_layout(lay, rgba(color))
        snap.restore()

    @staticmethod
    def line(snap, color, width, pts):
        b = Gsk.PathBuilder()
        for i, (x, y) in enumerate(pts):
            (b.line_to if i else b.move_to)(x, y)
        stroke = Gsk.Stroke.new(width)
        stroke.set_line_join(Gsk.LineJoin.ROUND)
        stroke.set_line_cap(Gsk.LineCap.ROUND)
        snap.append_stroke(b.to_path(), stroke, rgba(color))

    @staticmethod
    def dot(snap, c, x, y):
        for radius, color in ((6, c["surface"]), (4, c["series"])):
            b = Gsk.PathBuilder()
            b.add_circle(point(x, y), radius)
            snap.append_fill(b.to_path(), Gsk.FillRule.WINDING, rgba(color))

    def do_snapshot(self, snap):
        w, h = self.get_width(), self.get_height()
        c = DARK if Adw.StyleManager.get_default().get_dark() else LIGHT
        if not self.points:
            lay, tw, th = self.text("No data yet", 10)
            self.put(snap, lay, c["soft"], (w - tw) / 2, (h - th) / 2)
            return
        vals = [v for _, v in self.points]
        lo, hi = (0, max(vals + [1])) if self.kind == "bars" else (min(vals), max(vals))
        if self.usual:
            lo = min(lo, self.usual[0] - self.usual[1])
            hi = max(hi, self.usual[0] + self.usual[1])
        if self.kind == "line":
            pad = (hi - lo) * .08 or 1
            lo, hi = lo - pad, hi + pad
        ticks, digits = nice_ticks(lo, hi)
        labels = [self.text(f"{t:,.{digits}f}") for t in ticks]
        left, right, top, bottom = max(l[1] for l in labels) + 10, w - 8, 10, h - 22
        self.plot_x = (left, right)

        def y(v):
            return bottom - (bottom - top) * (v - lo) / (hi - lo)
        if self.usual:
            mid, spread = self.usual
            snap.append_color(rgba(c["band"]), rect(left, y(mid + spread), right - left,
                                                    y(mid - spread) - y(mid + spread)))
        for t, (lay, tw, th) in zip(ticks, labels):
            snap.append_color(rgba(c["grid"]), rect(left, round(y(t)), right - left, 1))
            self.put(snap, lay, c["soft"], left - tw - 6, y(t) - th / 2)
        n = len(self.points)
        if self.kind == "bars":
            slot = (right - left) / n
            bw = min(24, max(2, slot - 2))
            xs = [left + slot * (i + .5) for i in range(n)]
            for i, v in enumerate(vals):
                if v <= 0:
                    continue
                x0, y0, r = xs[i] - bw / 2, y(v), min(4, bw / 2, bottom - y(v))
                b = Gsk.PathBuilder()
                b.move_to(x0, bottom)
                b.line_to(x0, y0 + r)
                b.svg_arc_to(r, r, 0, False, True, x0 + r, y0)
                b.line_to(x0 + bw - r, y0)
                b.svg_arc_to(r, r, 0, False, True, x0 + bw, y0 + r)
                b.line_to(x0 + bw, bottom)
                b.close()
                snap.append_fill(b.to_path(), Gsk.FillRule.WINDING,
                                 rgba(c["series"], 1 if i == self.hover or self.points[i][0] == self.selected
                                      or (self.hover is None and not self.selected) else .45))
        else:
            xs = [left + (right - left) * (i / (n - 1) if n > 1 else .5) for i in range(n)]
            if n > 1:
                self.line(snap, c["series"], 2, [(x, y(v)) for x, v in zip(xs, vals)])
            self.dot(snap, c, xs[-1], y(vals[-1]))
        for i in {0, n - 1}:
            lay, tw, th = self.text(short_day(self.points[i][0]))
            x = (left + right - tw) / 2 if n == 1 else left if i == 0 else right - tw
            self.put(snap, lay, c["soft"], x, bottom + 5)
        if self.hover is not None and self.hover < n:
            self.tooltip(snap, c, xs[self.hover], y(vals[self.hover]), w, top, bottom)

    def tooltip(self, snap, c, x, y, w, top, bottom):
        if self.kind == "line":
            snap.append_color(rgba(c["soft"]), rect(round(x), top, 1, bottom - top))
            self.dot(snap, c, x, y)
        day, v = self.points[self.hover]
        a, b = self.text(self.fmt(v), 10, True), self.text(short_day(day))
        bw, bh = max(a[1], b[1]) + 16, a[2] + b[2] + 10
        bx = x + 10 if x + 10 + bw < w else x - 10 - bw
        by = max(2, min(y - bh / 2, bottom - bh))
        snap.append_color(rgba(c["ink"]), rect(bx, by, bw, bh))
        self.put(snap, a[0], c["surface"], bx + 8, by + 5)
        self.put(snap, b[0], c["surface"], bx + 8, by + 5 + a[2])


class HourMap(Gtk.Widget):
    """Weekday by hour. One hue, stronger means more keystrokes."""
    __gtype_name__ = "NeurAiWaveHourMap"
    DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

    def __init__(self):
        super().__init__(hexpand=True, height_request=190, has_tooltip=True,
                         accessible_role=Gtk.AccessibleRole.IMG)
        self.grid = []
        self.connect("query-tooltip", self.tip)
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_: self.queue_draw())

    def set_data(self, grid):
        if grid != self.grid:
            self.grid = grid
            self.queue_draw()
            top = max((v, d, h) for d, r in enumerate(grid) for h, v in enumerate(r))
            self.update_property([Gtk.AccessibleProperty.LABEL], [
                f"Typing by hour. Busiest: {self.DAYS[top[1]]} at {top[2]}:00, about {top[0]:,} keystrokes."])

    def cell(self):
        return 40, 2, (self.get_width() - 40) / 24, (self.get_height() - 22) / 7

    def tip(self, _w, x, y, _kb, tooltip):
        left, top, cw, ch = self.cell()
        h, d = int((x - left) // cw), int((y - top) // ch)
        if not self.grid or not (0 <= h < 24 and 0 <= d < 7):
            return False
        tooltip.set_text(f"{self.DAYS[d]} {h:02}:00 to {h + 1:02}:00\nAbout {self.grid[d][h]:,} keystrokes")
        return True

    def do_snapshot(self, snap):
        c = DARK if Adw.StyleManager.get_default().get_dark() else LIGHT
        left, top, cw, ch = self.cell()
        peak = max([v for r in self.grid for v in r] + [1])
        for d, row in enumerate(self.grid or [[0] * 24] * 7):
            lay, _tw, th = Chart.text(self, self.DAYS[d])
            Chart.put(snap, lay, c["soft"], 0, top + ch * d + (ch - th) / 2)
            for h, v in enumerate(row):
                box = rect(left + cw * h + 1, top + ch * d + 1, cw - 2, ch - 2)
                snap.append_color(rgba(c["band"], .5), box)
                if v:
                    snap.append_color(rgba(c["series"], .2 + .8 * (v / peak) ** .7), box)
        for h in (0, 6, 12, 18):
            lay, _tw, _th = Chart.text(self, f"{h:02}:00")
            Chart.put(snap, lay, c["soft"], left + cw * h + 1, top + ch * 7 + 4)
