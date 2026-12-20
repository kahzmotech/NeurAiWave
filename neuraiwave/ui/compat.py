"""Stand-ins for widgets that libadwaita gained after 1.5, so older systems work too."""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402


def wrap_box(children, spacing=8):
    """Puts children side by side and continues on the next line when full."""
    if hasattr(Adw, "WrapBox"):  # 1.7
        box = Adw.WrapBox(child_spacing=spacing, line_spacing=spacing)
        for c in children:
            box.append(c)
        return box
    box = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=spacing, row_spacing=spacing,
                      min_children_per_line=2, max_children_per_line=12)
    for c in children:
        c.set_halign(Gtk.Align.START)
        box.append(c)
        c.get_parent().set_focusable(False)  # focus the button, not the cell around it
    return box


def spinner(**props):
    if hasattr(Adw, "Spinner"):  # 1.6
        return Adw.Spinner(**props)
    return Gtk.Spinner(spinning=True, **props)
