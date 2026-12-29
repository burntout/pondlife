"""Controls over the score that appear only while they are of use."""

from gi.repository import GLib, Gtk

HIDE_DELAY_MS = 2000


class OverlayControls(Gtk.Box):
    """Shown while the pointer moves over `area`, or a control has the focus.

    Hidden controls are only transparent, so that Tab can still reach them.
    """

    def __init__(self, area: Gtk.Widget):
        super().__init__(halign=Gtk.Align.END, valign=Gtk.Align.END,
                         margin_end=24, margin_bottom=24)
        self.add_css_class("linked")
        self.add_css_class("overlay-controls")
        self._timer = 0
        motion = Gtk.EventControllerMotion()
        motion.connect("enter", self._on_motion)
        motion.connect("motion", self._on_motion)
        area.add_controller(motion)
        # A touch does not move the pointer.
        touch = Gtk.GestureClick(touch_only=True,
                                 propagation_phase=Gtk.PropagationPhase.CAPTURE)
        touch.connect("pressed", lambda *_: self.reveal())
        area.add_controller(touch)
        self._hover = Gtk.EventControllerMotion()
        self._hover.connect("notify::contains-pointer", lambda *_: self.reveal())
        self.add_controller(self._hover)
        self._focus = Gtk.EventControllerFocus()
        self._focus.connect("notify::contains-focus", lambda *_: self.reveal())
        self.add_controller(self._focus)
        self._position = None
        self.reveal()

    def _on_motion(self, _controller, x: float, y: float) -> None:
        # GTK also reports motion when the content moves under a still pointer.
        if (x, y) != self._position:
            self._position = x, y
            self.reveal()

    def reveal(self) -> None:
        self.remove_css_class("hidden")
        if self._timer:
            GLib.source_remove(self._timer)
        self._timer = GLib.timeout_add(HIDE_DELAY_MS, self._hide)

    def _hide(self) -> bool:
        self._timer = 0
        if not (self._hover.contains_pointer() or self._focus.contains_focus()):
            self.add_css_class("hidden")
        return GLib.SOURCE_REMOVE
