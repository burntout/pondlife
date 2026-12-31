"""The list of keywords that opens while typing code.

GtkSourceView has such a list too, but it takes its content from an asynchronous method
whose callback Python cannot call: PyGObject crashes.
"""

from gi.repository import Gdk, GLib, Gtk, GtkSource

from .accessible import set_accessible_name
from .completion import Completion, complete
from .i18n import _

_STEPS = {Gdk.KEY_Up: -1, Gdk.KEY_KP_Up: -1, Gdk.KEY_Down: 1, Gdk.KEY_KP_Down: 1,
          Gdk.KEY_Page_Up: -8, Gdk.KEY_Page_Down: 8}
_ACCEPT = (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Tab)
_HEIGHT = 240


class CompletionPopup:
    """Watches `view`, which keeps the keyboard focus while the list is open."""

    def __init__(self, view: GtkSource.View):
        self._view = view
        self._buffer = view.get_buffer()
        self._completion = Completion(0, [])
        self._requested = False  # with the keyboard shortcut, not by typing
        self._typed = False  # a character since the last update
        self._edited = False
        self._update_id = 0

        self._names = Gtk.StringList()
        self._selection = Gtk.SingleSelection(model=self._names)
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self._set_up_row)
        factory.connect("bind", lambda _factory, item: item.get_child().set_label(
            item.get_item().get_string()))
        self._list = Gtk.ListView(model=self._selection, factory=factory,
                                  single_click_activate=True)
        self._list.connect("activate", lambda _list, position: self._accept(position))
        set_accessible_name(self._list, _("Keywords"))
        scroller = Gtk.ScrolledWindow(
            child=self._list, hscrollbar_policy=Gtk.PolicyType.NEVER,
            propagate_natural_height=True, max_content_height=_HEIGHT,
            width_request=240)
        self.popover = Gtk.Popover(
            child=scroller, autohide=False, has_arrow=False, can_focus=False,
            position=Gtk.PositionType.BOTTOM, halign=Gtk.Align.START)
        self.popover.add_css_class("completion")
        self.popover.set_parent(view)

        self._handlers = [
            self._buffer.connect_after("insert-text", self._on_inserted),
            self._buffer.connect("changed", self._on_changed),
            self._buffer.connect("notify::cursor-position", self._queue_update),
        ]
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._on_key)
        view.add_controller(keys)
        focus = Gtk.EventControllerFocus()
        focus.connect("leave", lambda _focus: self.close())
        view.add_controller(focus)

    @property
    def is_open(self) -> bool:
        return self.popover.get_visible()

    def open(self) -> None:
        """Show every name that fits, even if nothing has been typed yet."""
        self._requested = True
        self._view.scroll_mark_onscreen(self._buffer.get_insert())
        self._show()

    def close(self) -> None:
        self._requested = False
        self.popover.popdown()

    def destroy(self) -> None:
        if self._update_id:
            GLib.source_remove(self._update_id)
            self._update_id = 0
        for handler in self._handlers:
            self._buffer.disconnect(handler)
        self._handlers.clear()
        self.popover.unparent()

    # --- Following the text -----------------------------------------------

    def _on_inserted(self, _buffer, _end, text, size) -> None:
        # The signal's text can run on past the part that was inserted.
        text = text.encode()[:size].decode(errors="replace")
        # Longer texts come from the clipboard, a file or the page layout panel.
        self._typed = len(text) == 1 and self._view.has_focus()

    def _on_changed(self, _buffer) -> None:
        self._edited = True
        self._queue_update()

    def _queue_update(self, *_args) -> None:
        # One edit causes several signals, so wait until it is complete.
        if not self._update_id:
            self._update_id = GLib.idle_add(
                self._update, priority=GLib.PRIORITY_DEFAULT)

    def _update(self) -> bool:
        self._update_id = 0
        typed, edited = self._typed, self._edited
        self._typed = self._edited = False
        if typed or edited and self.is_open:
            self._show()
        else:
            self.close()  # the cursor has moved away
        return GLib.SOURCE_REMOVE

    # --- The list ---------------------------------------------------------

    @staticmethod
    def _set_up_row(_factory, item) -> None:
        item.set_child(Gtk.Label(xalign=0))

    def _show(self) -> None:
        cursor = self._buffer.get_iter_at_mark(self._buffer.get_insert())
        text = self._buffer.get_text(*self._buffer.get_bounds(), True)
        found = complete(text, cursor.get_offset())
        word = text[found.start:cursor.get_offset()]
        # After a complete name, Enter must start a new line, not choose another name.
        if not found.names or not self._requested and (not word or word in found.names):
            self.close()
            return
        self._completion = found
        self._names.splice(0, self._names.get_n_items(), found.names)
        self._select(0)
        start = self._view.get_iter_location(self._buffer.get_iter_at_offset(found.start))
        start.x, start.y = self._view.buffer_to_window_coords(
            Gtk.TextWindowType.WIDGET, start.x, start.y)
        self.popover.set_pointing_to(start)
        self.popover.popup()

    def _select(self, position: int) -> None:
        self._list.scroll_to(position, Gtk.ListScrollFlags.SELECT, None)
        # The focus stays in the code, so a screen reader does not notice the list.
        self._view.announce(self._completion.names[position],
                            Gtk.AccessibleAnnouncementPriority.MEDIUM)

    def _on_key(self, _controller, key, _code, state) -> bool:
        modifiers = state & Gtk.accelerator_get_default_mod_mask()
        if key == Gdk.KEY_space and modifiers == Gdk.ModifierType.CONTROL_MASK:
            self.open()
            return Gdk.EVENT_STOP
        if not self.is_open or modifiers:
            return Gdk.EVENT_PROPAGATE
        if key == Gdk.KEY_Escape:
            self.close()
        elif key in _ACCEPT:
            self._accept(self._selection.get_selected())
        elif key in _STEPS:
            last = self._names.get_n_items() - 1
            position = self._selection.get_selected() + _STEPS[key]
            self._select(max(0, min(position, last)))
        else:
            return Gdk.EVENT_PROPAGATE
        return Gdk.EVENT_STOP

    def _accept(self, position: int) -> None:
        name = self._completion.names[position]
        self.close()
        start = self._buffer.get_iter_at_offset(self._completion.start)
        self._buffer.begin_user_action()  # one step to undo
        self._buffer.delete(
            start, self._buffer.get_iter_at_mark(self._buffer.get_insert()))
        self._buffer.insert(start, name)
        self._buffer.end_user_action()
