"""The bar above the code for finding and replacing text."""

from gi.repository import Gdk, Gtk, GtkSource

from .accessible import set_accessible_name
from .i18n import _


def _button(icon: str, tooltip: str, action: str) -> Gtk.Button:
    button = Gtk.Button(icon_name=icon, tooltip_text=tooltip, action_name=action)
    button.add_css_class("flat")
    return button


class FindBar(Gtk.Revealer):
    """Finds text without regard to case. The current match is the selection."""

    def __init__(self, view: GtkSource.View):
        super().__init__()
        self._view = view
        self._buffer = view.get_buffer()
        self._settings = GtkSource.SearchSettings(wrap_around=True)
        self._context = GtkSource.SearchContext(
            buffer=self._buffer, settings=self._settings, highlight=False)
        self._context.connect("notify::occurrences-count", self._show_count)
        # Where typing starts to look, so that each letter does not move it on.
        self._origin = self._buffer.create_mark(
            None, self._buffer.get_start_iter(), True)

        self.entry = Gtk.SearchEntry(placeholder_text=_("Find"), hexpand=True)
        set_accessible_name(self.entry, _("Find"))
        self.entry.connect("search-changed", self._on_search_changed)
        self.entry.connect("activate", lambda _entry: self.find_next())
        self._count = Gtk.Label()
        self._count.add_css_class("dim-label")
        self._count.add_css_class("numeric")
        find_row = Gtk.Box(spacing=6)
        for widget in (
            self.entry, self._count,
            _button("go-up-symbolic", _("Previous Match"), "win.find-previous"),
            _button("go-down-symbolic", _("Next Match"), "win.find-next"),
            _button("window-close-symbolic", _("Close"), "win.find-close"),
        ):
            find_row.append(widget)

        self._replacement = Gtk.Entry(placeholder_text=_("Replace with"), hexpand=True)
        set_accessible_name(self._replacement, _("Replace With"))
        self._replacement.connect("activate", lambda _entry: self.replace())
        self._replace_row = Gtk.Box(spacing=6)
        self._replace_row.append(self._replacement)
        self._replace_buttons = []
        for label, handler in ((_("_Replace"), self.replace),
                               (_("Replace _All"), self.replace_all)):
            button = Gtk.Button(label=label, use_underline=True, sensitive=False)
            button.connect("clicked", lambda _button, run=handler: run())
            self._replace_buttons.append(button)
            self._replace_row.append(button)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                      margin_top=6, margin_bottom=6, margin_start=6, margin_end=6)
        box.append(find_row)
        box.append(self._replace_row)
        self.set_child(box)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)

    def open(self, replace: bool) -> None:
        self._replace_row.set_visible(replace)
        selection = self._buffer.get_selection_bounds()
        if selection:
            start, end = selection
            if start.get_line() == end.get_line() and not self.has_focus_within():
                self.entry.set_text(self._buffer.get_text(start, end, True))
            self._buffer.move_mark(self._origin, start)
        else:
            self._buffer.move_mark(
                self._origin, self._buffer.get_iter_at_mark(self._buffer.get_insert()))
        self.set_reveal_child(True)
        self._context.set_highlight(True)
        self._sync_text()
        self.entry.grab_focus()
        self.entry.select_region(0, -1)

    def close(self) -> None:
        self._context.set_highlight(False)
        self.set_reveal_child(False)
        self._view.grab_focus()

    def has_focus_within(self) -> bool:
        focus = self.get_root().get_focus()
        return bool(focus and focus.is_ancestor(self))

    def find_next(self) -> None:
        self._sync_text()
        _start, end = self._current()
        self._go(self._context.forward(end))

    def find_previous(self) -> None:
        self._sync_text()
        start, _end = self._current()
        self._go(self._context.backward(start))

    def replace(self) -> None:
        """Replace the current match, and go to the next one."""
        self._sync_text()
        start, end = self._current()
        # Only a match, and not other text that happens to be selected.
        found, first, last, _wrapped = self._context.forward(start)
        if found and first.equal(start) and last.equal(end):
            self._context.replace(first, last, self._replacement.get_text(), -1)
            self._buffer.place_cursor(last)
        self.find_next()

    def replace_all(self) -> None:
        self._sync_text()
        if self._settings.get_search_text():
            self._context.replace_all(self._replacement.get_text(), -1)

    def _current(self) -> tuple[Gtk.TextIter, Gtk.TextIter]:
        bounds = self._buffer.get_selection_bounds()
        if bounds:
            return bounds
        cursor = self._buffer.get_iter_at_mark(self._buffer.get_insert())
        return cursor, cursor.copy()

    def _go(self, result) -> None:
        found, start, end, _wrapped = result
        if found:
            self._buffer.select_range(start, end)
            self._view.scroll_to_mark(self._buffer.get_insert(), 0.1, False, 0, 0)
        self._show_count()
        if self._count.get_label():
            self.announce(self._count.get_label(),
                          Gtk.AccessibleAnnouncementPriority.MEDIUM)

    def _sync_text(self) -> None:
        # The entry reports a change only after a short pause in typing.
        self._settings.set_search_text(self.entry.get_text() or None)

    def _on_search_changed(self, _entry) -> None:
        self._sync_text()
        if self.get_reveal_child() and self.entry.get_text():
            self._go(self._context.forward(
                self._buffer.get_iter_at_mark(self._origin)))

    def _show_count(self, *_args) -> None:
        text = self._settings.get_search_text()
        total = self._context.get_occurrences_count()  # -1 while it is counting
        for button in self._replace_buttons:
            button.set_sensitive(bool(text) and total != 0)
        if not text or total < 0:
            self._count.set_label("")
        elif total == 0:
            self._count.set_label(_("No results"))
        else:
            position = self._context.get_occurrence_position(*self._current())
            self._count.set_label(_("{position} of {total}").format(
                position=max(position, 0), total=total))

    def _on_key(self, _controller, key, _code, state) -> bool:
        if key == Gdk.KEY_Escape:
            self.close()
            return True
        if (key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter)
                and state & Gdk.ModifierType.SHIFT_MASK):
            self.find_previous()
            return True
        return False
