"""The dashboard."""
import statistics
import subprocess
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from .. import __version__, netlock, paths, pet, service  # noqa: E402
from ..agent import TAGS, launcher  # noqa: E402
from ..analysis import MIN_RECENT, REF_DAYS  # noqa: E402
from ..client import AgentError, NotRunning, ask  # noqa: E402
from ..features import FEATURES  # noqa: E402
from ..patterns import EVERYDAY, LEVEL_TEXT, PATTERNS  # noqa: E402
from .charts import Chart, HourMap, short_day  # noqa: E402
from .compat import spinner, wrap_box  # noqa: E402
from .strainpage import StrainPage  # noqa: E402
from .taptest import TapTest  # noqa: E402
from .typetest import WARNING, TypeTest, notes_box  # noqa: E402

CSS = """
.tile { padding: 14px 16px; }
.tile .value { font-size: 26px; font-weight: 700; }
.result { padding: 18px 20px; }
.result .head { font-size: 22px; font-weight: 700; }
.pad { padding: 14px 16px; }
flowboxchild { padding: 0; }
button.tag { border-radius: 99px; padding: 4px 14px; font-weight: 500; }
button.choice { font-weight: 500; }
button.number { padding-left: 0; padding-right: 0; min-width: 0; }
button.choice:checked { background: #2370cd; color: #ffffff; }
button.tag:checked { background: #2370cd; color: #ffffff; }
levelbar block.filled { background-color: #338ced; }
"""
ICONS = {"learning": "content-loading-symbolic", "steady": "object-select-symbolic",
         "watch": "dialog-information-symbolic", "doctor": "dialog-warning-symbolic",
         "urgent": "dialog-error-symbolic"}
STATE = {"running": "Recording", "paused": "Paused", "no-capture": "Keyboard service not connected",
         "locked": "Locked", "new": "Not set up", "error": "Problem"}
TONE = {"doctor": "warning", "urgent": "error", "steady": "success"}


def label(text="", *classes, **kw):
    return Gtk.Label(label=text, wrap=True, xalign=0, css_classes=list(classes), **kw)


def vbox(*children, spacing=8, **kw):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing, **kw)
    for c in children:
        b.append(c)
    return b


def button(text, fn, *classes):
    b = Gtk.Button(label=text, css_classes=list(classes), valign=Gtk.Align.CENTER)
    b.connect("clicked", lambda _b: fn())
    return b


def size_text(n):
    return f"{n / 1024:,.0f} KB" if n < 1 << 20 else f"{n / (1 << 20):,.1f} MB"


def row(title, subtitle="", suffix=None):
    r = Adw.ActionRow(title=GLib.markup_escape_text(title), subtitle=GLib.markup_escape_text(subtitle))
    if suffix:
        r.add_suffix(suffix)
    return r


def flow(children, most, spacing=12):
    """Side by side when there is room, stacked when there is not."""
    f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=1,
                    max_children_per_line=most, column_spacing=spacing, row_spacing=spacing)
    for c in children:
        f.append(c)
        c.get_parent().set_focusable(False)
    return f


class Tile(Gtk.Box):
    def __init__(self, title):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True,
                         css_classes=["card", "tile"])
        self.value, self.note = label("–", "value"), label("", "dim-label", "caption")
        for w in (label(title, "dim-label"), self.value, self.note):
            self.append(w)

    def set(self, value, note):
        self.value.set_label(value)
        self.note.set_label(note)


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="NeurAiWave", default_width=1040, default_height=820,
                         width_request=360, height_request=420)
        self.s, self.filling, self.series_at = None, False, 0
        self.activity_at, self.polled_at, self.picked = 0, 0, None
        self.toasts = Adw.ToastOverlay()
        self.root = Gtk.Stack()
        self.toasts.set_child(self.root)
        self.set_content(self.toasts)
        self.build_gate()
        self.build_main()
        self.refresh()
        GLib.timeout_add(1500, self.poll)

    # ---- helpers ---------------------------------------------------------
    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(text)))

    def ask(self, do, done="", **args):
        try:
            r = ask(do, **args)
        except AgentError as e:
            self.toast(str(e))
            return None
        if done:
            self.toast(done)
        self.refresh()
        return r

    def ask_quietly(self, do):
        try:
            ask(do, timeout=5)
        except AgentError:
            pass

    def page(self, name, title, icon, *children):
        box = vbox(*children, spacing=16, margin_top=20, margin_bottom=28, margin_start=16, margin_end=16)
        self.stack.add_titled_with_icon(
            Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=940),
                               hscrollbar_policy=Gtk.PolicyType.NEVER), name, title, icon)

    # ---- setup and unlock -------------------------------------------------
    def build_gate(self):
        self.gate = Adw.StatusPage(icon_name="channel-secure-symbolic", vexpand=True)
        self.gate_box = vbox(spacing=14, halign=Gtk.Align.CENTER)
        self.gate.set_child(self.gate_box)
        self.root.add_named(vbox(Adw.HeaderBar(), self.gate, spacing=0), "gate")
        self.gate_kind = None

    def show_gate(self, kind, message=""):
        self.root.set_visible_child_name("gate")
        if self.gate_kind == (kind, message):
            return
        self.gate_kind = (kind, message)
        while c := self.gate_box.get_first_child():
            self.gate_box.remove(c)
        if kind == "new":
            self.gate.set_title("Welcome to NeurAiWave")
            self.gate.set_description("It learns how you type and tells you if that changes.")
            terms = Adw.PreferencesGroup()
            for t, d in (("It records timing, not text", "How long keys are held, gaps, pauses and corrections. "
                          "Never which letters you type."),
                         ("It stays on this computer", "Data is encrypted, and the app is blocked from the network."),
                         ("It is not a doctor", "It can miss real problems and flag harmless changes. "
                          "If you feel unwell, get medical help, whatever it shows.")):
                terms.add(row(t, d))
            agree = Gtk.CheckButton(label="I am an adult, this is my own typing, and I understand this")
            number = Adw.EntryRow(title="Emergency number where you live. Please check it",
                                  text=self.s["suggested_number"])
            terms.add(number)
            words = [Adw.PasswordEntryRow(title=t) for t in ("Passphrase (10 characters or more)", "Passphrase again")]
            if self.s.get("need_passphrase"):
                terms.add(row("This system needs a passphrase", "It cannot tie the encryption key to this computer. You "
                              "enter the passphrase after each login. If you forget it, the data is lost."))
                for w in words:
                    terms.add(w)

            def begin():
                one, two = (w.get_text() for w in words)
                if one != two:
                    self.toast("The passphrases do not match.")
                else:
                    self.ask("consent", emergency=number.get_text().strip(), passphrase=one)
            go = button("Start", begin, "suggested-action", "pill")
            go.set_halign(Gtk.Align.CENTER)
            go.set_sensitive(False)
            agree.connect("toggled", lambda b: go.set_sensitive(b.get_active()))
            for w in (terms, agree, go):
                self.gate_box.append(w)
        elif kind == "locked":
            self.gate.set_title("Locked")
            self.gate.set_description("Enter your passphrase. Nothing is recorded while locked.")
            entry = Gtk.PasswordEntry(show_peek_icon=True, width_chars=32)
            entry.connect("activate", lambda e: self.ask("unlock", passphrase=e.get_text()))
            self.gate_box.append(entry)
            self.gate_box.append(button("Unlock", lambda: self.ask("unlock", passphrase=entry.get_text()),
                                        "suggested-action", "pill"))
        elif kind == "off":
            self.gate.set_title("The background agent is not running")
            self.gate.set_description("It normally starts when you log in.")
            self.gate_box.append(button("Start it now", self.start_agent, "suggested-action", "pill"))
        else:
            self.gate.set_title("NeurAiWave could not open your data")
            self.gate.set_description(GLib.markup_escape_text(message))
            self.gate_box.append(button("Delete the data and start again", self.delete_all, "destructive-action"))

    def start_agent(self):
        problem = service.start()
        if problem:
            self.gate.set_description(GLib.markup_escape_text(problem))
        self.refresh()

    # ---- main view --------------------------------------------------------
    def build_main(self):
        self.stack = Adw.ViewStack(vexpand=True)
        header = Adw.HeaderBar(title_widget=Adw.ViewSwitcher(stack=self.stack,
                                                             policy=Adw.ViewSwitcherPolicy.WIDE))
        self.pause = Gtk.ToggleButton(icon_name="media-playback-pause-symbolic", tooltip_text="Pause recording")
        self.pause.connect("toggled", self.on_pause)
        header.pack_start(self.pause)
        self.demo_banner = Adw.Banner(title="Demo: this is an invented person, not you",
                                      button_label="Simulate a sudden change")
        self.demo_banner.connect("button-clicked", lambda _b: self.ask("demo_sudden"))
        self.alert_banner = Adw.Banner(title="Your typing changed suddenly. Please do the quick check.",
                                       button_label="Check now")
        self.alert_banner.connect("button-clicked", lambda _b: self.check_now())
        self.trouble = Adw.Banner(use_markup=False)
        bottom = Adw.ViewSwitcherBar(stack=self.stack)
        self.root.add_named(vbox(header, self.demo_banner, self.alert_banner, self.trouble, self.stack, bottom, spacing=0), "main")
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 720sp"))
        narrow.add_setter(bottom, "reveal", True)
        narrow.add_setter(header, "title-widget", Adw.WindowTitle(title="NeurAiWave"))
        self.add_breakpoint(narrow)
        keys = Gtk.ShortcutController(scope=Gtk.ShortcutScope.GLOBAL)
        for i, name in enumerate(("overview", "trends", "health", "strain", "privacy", "settings"), 1):
            keys.add_shortcut(Gtk.Shortcut.new(
                Gtk.ShortcutTrigger.parse_string(f"<Control>{i}"),
                Gtk.CallbackAction.new(lambda *_a, n=name: self.stack.set_visible_child_name(n) or True)))
        self.add_controller(keys)
        self.build_overview()
        self.build_trends()
        self.build_health()
        self.strain = StrainPage(self, Tile, flow, button, row)
        self.page("strain", "Strain", "preferences-desktop-accessibility-symbolic", *self.strain.children)
        self.build_privacy()
        self.build_settings()

    def build_overview(self):
        self.result_icon = Gtk.Image(pixel_size=32, valign=Gtk.Align.START)
        self.result_head, self.result_text = label("", "head"), label("")
        self.progress = Gtk.ProgressBar(visible=False)
        words = vbox(self.result_head, self.result_text, self.progress, hexpand=True)
        result = Gtk.Box(spacing=16, css_classes=["card", "result"])
        for w in (self.result_icon, words, button("Check me now", self.check_now, "pill")):
            result.append(w)
        self.t_today, self.t_min = Tile("Keystrokes today"), Tile("Right now")
        self.t_total, self.t_state = Tile("All keystrokes"), Tile("Status")
        tiles = flow((self.t_today, self.t_min, self.t_total, self.t_state), 4)
        self.tags = {}
        for text in TAGS:
            b = Gtk.ToggleButton(label=text, css_classes=["tag"])
            b.connect("toggled", lambda _b, t=text: self.filling or self.ask("tag", text=t))
            self.tags[text] = b
        tags = wrap_box(self.tags.values())
        today = vbox(label("Anything different today?", "heading"),
                     label("Tap what fits. It helps explain changes later, and appears in your report.",
                           "dim-label", "caption"), tags, css_classes=["card", "pad"])
        quick_top = Gtk.Box(spacing=10)
        quick_top.append(label("Don't want to wait 14 days?", "heading", hexpand=True))
        quick_top.append(button("Quick typing test", self.type_test, "suggested-action"))
        self.quick = vbox(quick_top, label("Type for one minute and compare yourself with other people. " + WARNING,
                                           "dim-label"), css_classes=["card", "pad"], visible=False)
        self.day_chart = Chart("bars", "keystrokes", height=190)
        self.day_chart.on_click(self.show_day)
        self.range = Gtk.DropDown.new_from_strings(["7 days", "30 days", "90 days", "1 year"])
        self.range.set_selected(1)
        self.range.connect("notify::selected", lambda *_: self.fill_activity())
        day_head = Gtk.Box(spacing=8)
        day_head.append(label("Keystrokes per day", "heading", hexpand=True))
        day_head.append(self.range)
        self.day_text = label("Click a day to see more about it.", "dim-label")
        self.hours = HourMap()
        hours = vbox(label("When you type", "heading"),
                     label("Average keystrokes for each hour of the week. Stronger color means more typing.",
                           "dim-label", "caption"), self.hours, css_classes=["card", "pad"])
        self.net_app = row("NeurAiWave")
        self.net_pc = row("This computer")
        trust = Adw.PreferencesGroup(title="Internet")
        trust.add(self.net_app)
        trust.add(self.net_pc)
        self.page("overview", "Overview", "go-home-symbolic", result, self.quick, tiles, today,
                  vbox(day_head, self.day_chart, self.day_text, css_classes=["card", "pad"]), hours, trust)

    def build_trends(self):
        self.trend_info = label("", "dim-label")
        self.charts = {}
        cards = []
        for f, (name, unit, _) in FEATURES.items():
            chart = Chart("line", unit, 2 if f in ("rhythm", "asym") else 1 if f in ("fix", "pause", "double") else 0)
            note = label("", "dim-label", "caption")
            self.charts[f] = (chart, note)
            chart.set_property("width-request", 260)
            cards.append(vbox(label(name + (f" ({unit})" if unit else ""), "heading"), note, chart,
                              css_classes=["card", "pad"], spacing=4))
        self.page("trends", "Trends", "view-list-symbolic", self.trend_info, flow(cards, 2))

    def build_health(self):
        self.pattern_group = Adw.PreferencesGroup(
            title="Resemblance to research patterns",
            description="The bar shows how closely your change resembles a pattern. It is not your chance "
                        "of having a disease. Patterns overlap, so several can match at once.")
        self.pattern_rows = {}
        for key, p in PATTERNS.items():
            bar = Gtk.LevelBar(min_value=0, max_value=100, width_request=130, valign=Gtk.Align.CENTER)
            for name in (Gtk.LEVEL_BAR_OFFSET_LOW, Gtk.LEVEL_BAR_OFFSET_HIGH, Gtk.LEVEL_BAR_OFFSET_FULL):
                bar.remove_offset_value(name)
            num = Gtk.Label(width_chars=4, xalign=1)
            r = Adw.ExpanderRow(title=GLib.markup_escape_text(p["name"]), subtitle=p["evidence"])
            r.add_suffix(bar)
            r.add_suffix(num)
            r.add_row(row("What this looks like", p["about"]))
            why = row("What moved for you")
            r.add_row(why)
            r.add_row(row("If it stays", p["next"]))
            self.pattern_rows[key] = (r, bar, num, why)
            self.pattern_group.add(r)
        self.ai_head, self.ai_body = label("", "dim-label"), vbox(spacing=10)
        self.ai_button = button("Explain my result", lambda: self.ask("explain"), "suggested-action")
        self.ai_spin = spinner(visible=False)
        top = Gtk.Box(spacing=10)
        for w in (label("Explanation", "heading", hexpand=True), self.ai_spin, self.ai_button):
            top.append(w)
        self.ai_shown = None
        everyday = Adw.PreferencesGroup(title="Rule these out first")
        everyday.add(row("Everyday causes", ", ".join(EVERYDAY) + "."))
        self.notes = Adw.PreferencesGroup(title="Notes", description="Write down things that could change your "
                                          "typing, such as a new medicine or an injury.")
        self.note_entry = Adw.EntryRow(title="Add a note", show_apply_button=True)
        self.note_entry.connect("apply", self.on_note)
        self.notes.add(self.note_entry)
        self.note_rows, self.notes_shown = [], None
        rep = Adw.PreferencesGroup(title="For your doctor")
        rep.add(row("Save a report", "A readable web page. It is not encrypted once saved.",
                    button("Save…", self.save_report)))
        self.tap_text = label("", "dim-label")
        self.tap_charts = {}
        halves = []
        for side, name in (("left", "Left hand"), ("right", "Right hand")):
            c = self.tap_charts[side] = Chart("line", "taps", height=110)
            c.set_property("width-request", 240)
            halves.append(vbox(label(name, "caption-heading"), c, spacing=4))
        self.tap_flow = flow(halves, 2)
        tap_top = Gtk.Box(spacing=10)
        tap_top.append(label("Finger tap test", "heading", hexpand=True))
        tap_top.append(button("Start the test", lambda: TapTest(self.save_tap).present(self)))
        type_top = Gtk.Box(spacing=10)
        type_top.append(label("Quick typing test", "heading", hexpand=True))
        type_top.append(button("Start the test", self.type_test))
        self.type_head, self.type_text = label("", "heading"), label("", "dim-label")
        self.type_chart = Chart("line", "ms", height=110)
        self.type_hist = vbox(label("Key hold time in your tests (ms)", "caption-heading"), self.type_chart, spacing=4)
        trust = Gtk.Expander(label="How far to trust this", child=notes_box())
        trust.get_child().set_margin_top(8)
        self.page("health", "Health", "emblem-important-symbolic",
                  vbox(top, self.ai_head, self.ai_body, css_classes=["card", "pad"]),
                  vbox(type_top, self.type_head, self.type_text, self.type_hist, trust, css_classes=["card", "pad"]),
                  vbox(tap_top, self.tap_text, self.tap_flow, css_classes=["card", "pad"]),
                  self.pattern_group, everyday, self.notes, rep)

    def build_privacy(self):
        g = Adw.PreferencesGroup(title="Checked on this computer just now")
        self.p = {k: row(t) for k, t in (("net", "Internet access"), ("enc", "Encryption"), ("key", "Key"),
                                         ("data", "Stored data"), ("text", "What you type"))}
        for r in self.p.values():
            g.add(r)
        self.p["text"].set_subtitle("Never recorded. Only key type, hand and timing leave the keyboard service.")
        self.p["enc"].set_subtitle("AES-256-GCM on every record, dates included")
        pw = Adw.PreferencesGroup(title="Passphrase", description="Optional. With one, nothing is recorded after a "
                                  "restart until you unlock. If you forget it, the data cannot be recovered.")
        self.pw_old, self.pw_new = Adw.PasswordEntryRow(title="Current passphrase"), Adw.PasswordEntryRow(title="New passphrase (10 characters or more)")
        self.pw_again = Adw.PasswordEntryRow(title="New passphrase again")
        for w in (self.pw_old, self.pw_new, self.pw_again):
            pw.add(w)
        self.pw_remove = button("Remove", lambda: self.set_passphrase(True))
        self.pw_lock = button("Lock now", lambda: self.ask("lock"))
        actions = row("")
        for w in (self.pw_lock, self.pw_remove, button("Set passphrase", self.set_passphrase, "suggested-action")):
            actions.add_suffix(w)
        pw.add(actions)
        b = Adw.PreferencesGroup(title="Backup", description="Your key is made for this computer. Reinstalling the "
                                 "system or replacing the computer would lose your data without a backup.")
        self.backup_row = row("Save a backup", "", button("Save…", self.save_backup))
        b.add(self.backup_row)
        b.add(row("Restore a backup", "Replaces everything stored here now.", button("Restore…", self.restore_backup)))
        d = Adw.PreferencesGroup(title="Erase")
        d.add(row("Start a new baseline", "Use this after a lasting change you understand, such as an injury. "
                  "Earlier data is kept but no longer compared.", button("Start again", self.new_baseline)))
        d.add(row("Delete everything", "Destroys the key and all records. This cannot be undone.",
                  button("Delete…", self.delete_all, "destructive-action")))
        self.page("privacy", "Privacy", "channel-secure-symbolic", g, pw, b, d)

    def build_settings(self):
        g = Adw.PreferencesGroup(title="Emergency check")
        self.number = Adw.EntryRow(title="Emergency number", show_apply_button=True)
        self.number.connect("apply", lambda e: self.save(emergency=e.get_text().strip()))
        self.contact = Adw.EntryRow(title="Person to call next (name and number)", show_apply_button=True)
        self.contact.connect("apply", lambda e: self.save(contact=e.get_text().strip()[:100]))
        self.popups = Adw.SwitchRow(title="Open the check when typing changes suddenly")
        self.popups.connect("notify::active", lambda r, _: self.filling or self.save(popups=r.get_active()))
        for w in (self.number, self.contact, self.popups):
            g.add(w)
        a = Adw.PreferencesGroup(title="Medical model")
        self.model_row = row("MedPsy-4B")
        self.auto = Adw.SwitchRow(title="Explain by itself when the result changes")
        self.auto.connect("notify::active", lambda r, _: self.filling or self.save(auto_explain=r.get_active()))
        a.add(self.model_row)
        a.add(self.auto)
        k = Adw.PreferencesGroup(title="Storage")
        self.keep = Adw.SpinRow.new_with_range(60, 3650, 30)
        self.keep.set_title("Keep data for this many days")
        self.keep.set_subtitle("Older records are deleted, also notes, alerts and test results. Your baseline days are always kept")
        self.keep.connect("notify::value", self.on_keep)
        self.keep_timer = 0
        k.add(self.keep)
        about = Adw.PreferencesGroup(title="About")
        about.add(row(f"NeurAiWave {__version__}", "Created by Minhajul Hossain. Copyright © 2026. "
                      "Free for noncommercial use under the PolyForm Noncommercial License 1.0.0."))
        n = Adw.PreferencesGroup(title="Desktop pet")
        self.pet_on = Adw.SwitchRow(title="Show Nawi on the screen", subtitle="A small pet that shows what NeurAiWave is doing. "
                                    "Drag to move it, right-click for more. It never shows your results")
        self.pet_on.connect("notify::active", lambda r, _: self.filling or self.ask("pet_set", values={"on": r.get_active()}))
        self.pet_size = Adw.ComboRow(title="Size", model=Gtk.StringList.new(list(pet.SIZES)))
        self.pet_size.connect("notify::selected", lambda r, _: self.filling or self.ask(
            "pet_set", values={"size": list(pet.SIZES.values())[r.get_selected()]}))
        n.add(self.pet_on)
        n.add(self.pet_size)
        self.page("settings", "Settings", "emblem-system-symbolic", g, n, a, k, about)

    # ---- actions ----------------------------------------------------------
    def save(self, **values):
        self.ask("settings", "Saved", values=values)

    def on_keep(self, *_):
        if self.filling:
            return
        if self.keep_timer:
            GLib.source_remove(self.keep_timer)

        def later():
            self.keep_timer, days = 0, int(self.keep.get_value())
            r = self.ask("expiring", keep_days=days)
            if r and r["records"]:
                self.confirm("Delete older data?", f"{r['records']:,} records are older than {days} days, such as typing summaries, "
                             "notes, alerts and test results. This cannot be undone. Save a backup first if you may need them.",
                             "Delete", lambda: self.save(keep_days=days))
            elif r:
                self.save(keep_days=days)
            return False
        self.keep_timer = GLib.timeout_add(1200, later)

    def on_pause(self, b):
        if not self.filling:
            self.ask("pause", "Paused. The keyboard is closed." if b.get_active() else "Recording again",
                     on=b.get_active())

    def on_note(self, e):
        if self.ask("note", "Note saved", text=e.get_text()) is not None:
            e.set_text("")

    def check_now(self):
        subprocess.Popen([*launcher(), "emergency"], start_new_session=True)

    def show_day(self, day):
        self.picked = day
        try:
            d = ask("day", day=day)
        except AgentError as e:
            self.toast(str(e))
            return
        parts = [f"{short_day(day)}: {d['keys']:,} keystrokes"]
        names = {"speed": "keys/min", "hold": "ms key hold", "fix": "corrections per 100 keys",
                 "pause": "pauses per 100 keys"}
        for f, (value, usual) in d["measures"].items():
            digits = 0 if f in ("speed", "hold") else 1
            parts.append(f"{value:.{digits}f} {names[f]}" + (f" (usual {usual:.{digits}f})" if usual is not None else ""))
        if not d["measures"]:
            parts.append("not enough steady typing to measure")
        if d["notes"]:
            parts.append("notes: " + ", ".join(d["notes"]))
        self.day_text.set_label("  ·  ".join(parts))

    def type_test(self):
        TypeTest(self.save_typing).present(self)

    def save_typing(self, values):
        r = self.ask("typing", values=values)
        self.fill_typing()
        return r and r["judged"]

    def save_tap(self, r):
        if self.ask("tap", "Test saved", left=r["left"], right=r["right"]) is not None:
            self.fill_taps()

    def ask_passphrase(self, title, body, action, again, fn):
        group = Adw.PreferencesGroup()
        one = Adw.PasswordEntryRow(title="Backup passphrase")
        two = Adw.PasswordEntryRow(title="Same again")
        group.add(one)
        if again:
            group.add(two)
        d = Adw.AlertDialog(heading=title, body=body, extra_child=group)
        d.add_response("no", "Cancel")
        d.add_response("yes", action)
        d.set_response_appearance("yes", Adw.ResponseAppearance.SUGGESTED)

        def check(*_):
            d.set_response_enabled("yes", len(one.get_text()) >= 10 and (not again or one.get_text() == two.get_text()))
        for w in (one, two):
            w.connect("changed", check)
        check()
        d.connect("response", lambda _d, r: r == "yes" and fn(one.get_text()))
        d.present(self)

    def save_backup(self):
        def chosen(words):
            def done(d, res):
                try:
                    path = d.save_finish(res).get_path()
                except GLib.Error:
                    return
                self.ask("backup", "Backup saved", path=path, passphrase=words, timeout=120)
            Gtk.FileDialog(initial_name=time.strftime("neuraiwave-%Y-%m-%d.backup")).save(self, None, done)
        self.ask_passphrase("Save a backup", "Choose a passphrase of 10 characters or more. Without it nobody, "
                            "including you, can open the backup.", "Choose a place", True, chosen)

    def restore_backup(self):
        def done(d, res):
            try:
                path = d.open_finish(res).get_path()
            except GLib.Error:
                return

            def go(words):
                r = self.ask("restore", path=path, passphrase=words, timeout=120)
                if r is not None:
                    self.toast("Backup restored" + (f", except {r['skipped']} damaged records" if r["skipped"] else ""))
                    self.series_at = self.activity_at = 0
                    self.refresh()
            self.ask_passphrase("Restore this backup?", "Everything stored here now is replaced and cannot be "
                                "brought back.", "Replace and restore", False, go)
        Gtk.FileDialog().open(self, None, done)

    def set_passphrase(self, remove=False):
        new = "" if remove else self.pw_new.get_text()
        if not remove and (not new or new != self.pw_again.get_text()):
            self.toast("The new passphrases do not match.")
            return
        if self.ask("passphrase", "Passphrase removed" if remove else "Passphrase set",
                    old=self.pw_old.get_text(), new=new) is not None:
            for w in (self.pw_old, self.pw_new, self.pw_again):
                w.set_text("")

    def confirm(self, title, body, action, fn):
        d = Adw.AlertDialog(heading=title, body=body)
        d.add_response("no", "Cancel")
        d.add_response("yes", action)
        d.set_response_appearance("yes", Adw.ResponseAppearance.DESTRUCTIVE)
        d.connect("response", lambda _d, r: r == "yes" and fn())
        d.present(self)

    def delete_all(self):
        self.confirm("Delete everything?", "The key and all records are destroyed. This cannot be undone.",
                     "Delete", lambda: self.ask("delete_all", sure="delete"))

    def new_baseline(self):
        self.confirm("Start a new baseline?", f"NeurAiWave needs {REF_DAYS} typing days to learn your usual again. "
                     "Until then it cannot spot a slow change.", "Start again",
                     lambda: self.ask("new_baseline", "Learning your typing again"))

    def save_report(self):
        r = self.ask("report")
        if not r:
            return
        dialog = Gtk.FileDialog(initial_name=time.strftime("neuraiwave-report-%Y-%m-%d.html"))

        def done(d, res):
            try:
                f = d.save_finish(res)
            except GLib.Error:
                return
            try:
                f.replace_contents(r["html"].encode(), None, False, Gio.FileCreateFlags.PRIVATE, None)
                self.toast("Report saved")
            except GLib.Error as e:
                self.toast(f"Not saved: {e.message}")
        dialog.save(self, None, done)

    # ---- refresh ----------------------------------------------------------
    def poll(self):
        """Live while you look at it, nearly idle while you do not."""
        wait = 0 if self.is_active() else 60 if self.is_suspended() else 5
        if time.monotonic() - self.polled_at >= wait:
            self.refresh()
        return True

    def refresh(self):
        self.polled_at = time.monotonic()
        try:
            s = self.s = ask("status", timeout=5)
        except NotRunning:
            self.show_gate("off")
            return True
        if s["state"] in ("new", "locked", "error"):
            self.show_gate(s["state"], s["error"])
            return True
        self.gate_kind = None
        self.root.set_visible_child_name("main")
        self.filling = True
        try:
            self.fill(s)
        finally:
            self.filling = False
        return True

    def fill(self, s):
        level, t, cfg = s["level"], s["trend"], s["settings"]
        self.demo_banner.set_revealed(s["demo"])
        self.alert_banner.set_revealed(bool(s["alert"]))
        self.trouble.set_title(s["trouble"])
        self.trouble.set_revealed(bool(s["trouble"]))
        self.pause.set_active(cfg["paused"])
        head, text = LEVEL_TEXT[level]
        self.result_icon.set_from_icon_name(ICONS[level])
        self.result_icon.set_css_classes([TONE.get(level, "accent")])
        self.result_head.set_label(head)
        if level == "learning":
            if t["ref_days"] < REF_DAYS:
                text += f" Day {t['ref_days']} of {REF_DAYS} typing days."
                share = t["ref_days"] / REF_DAYS
            else:
                text += f" Your usual is learned. Comparing: day {t['recent_days']} of {MIN_RECENT}."
                share = t["recent_days"] / MIN_RECENT
            self.progress.set_fraction(min(1, share))
        self.progress.set_visible(level == "learning")
        self.quick.set_visible(level == "learning")
        self.result_text.set_label(text)

        self.t_today.set(f"{s['today']:,}", "all keys counted")
        self.t_min.set(f"{s['last_minute']:,}", "keys in the last minute")
        self.t_total.set(f"{s['total']:,}", f"{size_text(s['size'])} encrypted")
        self.t_state.set(STATE[s["state"]], s.get("keyboard") or "")
        for text, b in self.tags.items():
            b.set_active(text in s["tags"])
        if not self.activity_at or time.monotonic() - self.activity_at > 10:
            self.fill_activity()
            self.fill_taps()
            self.fill_typing()
            self.strain.fill()
        last = cfg["backup"]
        self.backup_row.set_subtitle(("Last saved " + time.strftime("%-d %b %Y", time.localtime(last)) if last
                                      else "Never saved") + ". Encrypted with a passphrase you choose.")

        blocked = s["network_blocked"] and netlock.is_locked()
        net = ("Blocked. The kernel refuses it a network connection (tested just now)." if blocked else
               "NOT BLOCKED. Stop NeurAiWave and reinstall it.")
        self.net_app.set_subtitle(net)
        self.net_pc.set_subtitle("Online. NeurAiWave cannot use this connection." if s["online"] else "Offline")
        self.p["net"].set_subtitle(net)
        key = s["key"]
        self.p["key"].set_subtitle(
            {"tpm2": "Sealed by this computer's TPM security chip", "demo": "Demo only, not protected",
             "none": "Not tied to this computer, which this system does not support. Protected by",
             "host": "Sealed to this system without a TPM. Add a passphrase for stronger protection."}
            .get(key["seal"], "Unknown") + (" your passphrase" if key["seal"] == "none" else
                                             " and your passphrase" if key["passphrase"] else ""))
        data = f"Encrypted records: {s['records']:,}. Size: {size_text(s['size'])}"
        if s["rejected"]:
            data += f". {s['rejected']} damaged or altered records were ignored"
        self.p["data"].set_subtitle(data)
        self.pw_old.set_visible(key["passphrase"])
        self.pw_remove.set_visible(key["passphrase"] and key["seal"] != "none")
        self.pw_lock.set_visible(key["passphrase"])

        for e, v in ((self.number, cfg["emergency"]), (self.contact, cfg["contact"])):
            if not e.get_delegate().has_focus() and e.get_text() != v:
                e.set_text(v)
        self.popups.set_active(cfg["popups"])
        self.pet_on.set_active(s["pet"]["on"])
        self.pet_size.set_selected(list(pet.SIZES.values()).index(s["pet"]["size"]))
        if t["level"] != cfg["seen"] and self.is_active():
            self.ask_quietly("seen")
        self.auto.set_active(cfg["auto_explain"])
        if not self.keep_timer:
            self.keep.set_value(cfg["keep_days"])
        self.model_row.set_title(s["model_name"])
        self.model_row.set_subtitle({"ready": "Ready. Runs on this computer only when needed.",
                                     "no-model": "Not downloaded. Run get-model.sh. Built-in text is used until then.",
                                     "no-runtime": "llama.cpp is not installed. Built-in text is used until then."}[s["model"]])
        self.fill_health(s)
        if time.monotonic() - self.series_at > 30 or not self.series_at:
            self.fill_trends(t)

    def fill_activity(self):
        try:
            a = ask("activity", days=(7, 30, 90, 365)[self.range.get_selected()])
        except AgentError:
            return
        self.activity_at = time.monotonic()
        self.day_chart.set_data(a["by_day"], label="Keystrokes per day")
        self.hours.set_data(a["grid"])

    def fill_typing(self):
        try:
            r = ask("typings")
        except AgentError:
            return
        tests, j = r["tests"], r["judged"]
        self.type_head.set_visible(bool(tests))
        self.type_hist.set_visible(len(tests) > 1)
        if not tests:
            self.type_text.set_label("One minute of typing, compared with other people. " + WARNING)
            return
        self.type_head.set_label("Last test: " + j["title"][0].lower() + j["title"][1:])
        self.type_text.set_label(", ".join(f"{name.lower()} {value}" for name, value, _ in j["rows"][:3]).capitalize()
                                 + f". {j['step']} {WARNING} It does not affect your main result.")
        self.type_chart.set_data([[time.strftime("%Y-%m-%d", time.localtime(t["t"])), t["hold"]] for t in tests],
                                 label="Key hold time in quick tests")

    def fill_taps(self):
        try:
            taps = ask("taps")["taps"]
        except AgentError:
            return
        self.tap_flow.set_visible(bool(taps))
        text = "Takes 30 seconds. Doctors use similar finger tapping to look at movement."
        if taps:
            last = taps[-1]
            text = f"Last test: left {last['left'][0]}, right {last['right'][0]} taps in 10 seconds."
            if len(taps) >= 4:
                mid = [statistics.median(t[s][0] for t in taps[:-1]) for s in ("left", "right")]
                text += f" Before that you usually made {mid[0]:.0f} and {mid[1]:.0f}."
            text += " Once a week, at the same time of day, works best. It does not affect your result."
        self.tap_text.set_label(text)
        for side, c in self.tap_charts.items():
            c.set_data([[time.strftime("%Y-%m-%d", time.localtime(t["t"])), t[side][0]] for t in taps],
                       label=f"{side} hand taps")

    def fill_trends(self, t):
        try:
            series = ask("series")["series"]
        except AgentError:
            return
        self.series_at = time.monotonic()
        self.trend_info.set_label(
            "One point per typing day. The gray band is your usual range."
            if t["features"] else "Charts fill in as you type. The gray band appears once your usual is learned.")
        for f, (chart, note) in self.charts.items():
            item = t["features"].get(f)
            usual = (item["usual"], item["scale"]) if item else None
            chart.set_data(series[f], usual, FEATURES[f][0])
            if item and "now" in item:
                side = "above" if item["z"] > 0 else "below"
                far = abs(item["z"]) >= 1
                note.set_label(f"Usual {chart.fmt(item['usual'])}, lately {chart.fmt(item['now'])}"
                               + (f", {side} your usual range" if far else ""))
            else:
                note.set_label("")

    def fill_health(self, s):
        scores = {p["id"]: p for p in s["trend"]["patterns"]}
        for key, (_r, bar, num, why) in self.pattern_rows.items():
            p = scores.get(key)
            bar.set_value(p["score"] if p else 0)
            num.set_label(f"{p['score']}" if p else "–")
            why.set_subtitle((", ".join(FEATURES[f][0] for f in p["because"]) or "Nothing yet") if p
                             else "Not enough data yet")
        busy = s["explaining"]
        self.ai_spin.set_visible(busy)
        self.ai_button.set_sensitive(not busy)
        e = s["explanation"]
        stamp = (e and e["t"], busy)
        if stamp != self.ai_shown:
            self.ai_shown = stamp
            while c := self.ai_body.get_first_child():
                self.ai_body.remove(c)
            if busy:
                self.ai_head.set_label("The local medical model is writing. This can take a minute or two.")
            elif not e:
                self.ai_head.set_label("Get your result in plain words. It is written on this computer.")
            else:
                when = time.strftime("%-d %b, %H:%M", time.localtime(e["t"]))
                self.ai_head.set_label(f"{e['source']}, {when}. It explains the result and can be wrong."
                                       + (f" Built-in text was used because {e['fallback']}." if e["fallback"] else ""))
                self.ai_body.append(label(e["summary"], selectable=True))
                self.ai_body.append(label(e["medical_context"], selectable=True))
                if e["level"] in ("watch", "doctor"):  # fixed advice, never left to the model
                    self.ai_body.append(label("What to do", "heading"))
                    self.ai_body.append(label(e["next_step"], selectable=True))
                for title, items in (("Everyday causes to think about", e["everyday_causes"]),
                                     ("To raise with a doctor", e["questions_for_doctor"])):
                    if items:
                        self.ai_body.append(label(title, "heading"))
                        self.ai_body.append(label("\n".join("•  " + i for i in items), selectable=True))
        ids = [n["id"] for n in s["notes"]]
        if ids != self.notes_shown:
            self.notes_shown = ids
            for r in self.note_rows:
                self.notes.remove(r)
            self.note_rows = []
            for n in reversed(s["notes"]):
                r = row(n["text"], time.strftime("%-d %b %Y", time.localtime(n["t"])),
                        button("Remove", lambda i=n["id"]: self.ask("delete_note", id=i), "flat"))
                self.note_rows.append(r)
                self.notes.add(r)


def main():
    netlock.engage()
    app = Adw.Application(application_id="org.neuraiwave.Dashboard" + (".Demo" if paths.DEMO else ""))

    def start(a):
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 800)
        (a.get_active_window() or Window(a)).present()
    app.connect("activate", start)
    app.run([])
