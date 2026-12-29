"""The page layout sidebar: settings that are written into the score's code."""

from collections.abc import Callable, Iterable

from gi.repository import Adw, Gtk

from .i18n import _
from .page_layout import LANDSCAPE, PORTRAIT, PageLayout

STAFF_SIZES = (11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 28, 30)
LINES_PER_PAGE = range(1, 21)
BARS_PER_LINE = range(1, 17)


class _ChoiceRow(Adw.ComboRow):
    """A row that offers a list of values, each with its label."""

    def __init__(self, title: str, choices: list[tuple[object, str]],
                 changed: Callable[[object], None], **properties):
        super().__init__(title=title, **properties)
        self._choices = choices
        self._values: list = []
        self._changed = changed
        self._updating = False
        self.show(choices[0][0])
        self.connect("notify::selected", self._on_selected)

    def show(self, value) -> None:
        """Select a value without reporting it as a change."""
        self._updating = True
        choices = self._choices
        if value not in [choice for choice, _label in choices]:  # from the code
            choices = [*choices, (value, f"{value:g}")]
        values = [choice for choice, _label in choices]
        if values != self._values:
            self._values = values
            self.set_model(Gtk.StringList.new([label for _value, label in choices]))
        self.set_selected(values.index(value))
        self._updating = False

    def _on_selected(self, *_args) -> None:
        if not self._updating:
            self._changed(self._values[self.get_selected()])


def _numbers(values: Iterable[int]) -> list[tuple[object, str]]:
    return [(None, _("Automatic")), *((value, str(value)) for value in values)]


class PageLayoutPanel(Gtk.Box):
    """Shows the settings in the code, and calls `change` with a setting and its value."""

    def __init__(self, change: Callable[[str, object], None]):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self._rows = {
            "orientation": _ChoiceRow(
                _("Orientation"),
                [(PORTRAIT, _("Portrait")), (LANDSCAPE, _("Landscape"))],
                lambda value: change("orientation", value)),
            "staff_size": _ChoiceRow(
                _("Staff Size"), _numbers(STAFF_SIZES),
                lambda value: change("staff_size", value)),
            "lines_per_page": _ChoiceRow(
                _("Lines per Page"), _numbers(LINES_PER_PAGE),
                lambda value: change("lines_per_page", value)),
            "bars_per_line": _ChoiceRow(
                _("Bars per Line"), _numbers(BARS_PER_LINE),
                lambda value: change("bars_per_line", value)),
        }
        self._group = Adw.PreferencesGroup(
            title=_("Page Layout"),
            description=_("These settings are part of the score’s code."))
        for row in self._rows.values():
            self._group.add(row)
        # As subtitles of the rows, these would leave too little room for the values.
        hints = Gtk.Label(
            label="\n\n".join((
                _("If lines overlap or bars run off the page, reduce the staff size."),
                # Translators: \\break is code, and stays as it is
                _("Bars per line replaces the \\break commands in the code."))),
            wrap=True, xalign=0)
        hints.add_css_class("dim-label")
        self._unreadable = Gtk.Label(
            label=_("The code has an unmatched bracket or quote. "
                    "Correct it to change the page layout."),
            wrap=True, xalign=0, visible=False)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                          margin_top=12, margin_bottom=12,
                          margin_start=12, margin_end=12)
        content.append(self._unreadable)
        content.append(self._group)
        content.append(hints)
        self.append(Gtk.ScrolledWindow(
            child=content, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))

    def update(self, layout: PageLayout | None) -> None:
        self._unreadable.set_visible(layout is None)
        self._group.set_sensitive(layout is not None)
        if layout is None:
            return
        orientation = self._rows["orientation"]
        orientation.set_sensitive(layout.orientation is not None)
        orientation.set_subtitle(
            "" if layout.orientation else _("The code sets a paper size of its own"))
        orientation.show(layout.orientation or PORTRAIT)
        self._rows["staff_size"].show(layout.staff_size)
        self._rows["lines_per_page"].show(layout.lines_per_page)
        self._rows["bars_per_line"].show(layout.bars_per_line)

    def focus(self) -> None:
        self._rows["orientation"].grab_focus()
