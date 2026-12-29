"""The main window: a LilyPond source editor."""

from gi.repository import Adw, Gdk, Gio, Gtk, GtkSource

UNTITLED = "Untitled.ly"
TEMPLATE = """\\version "2.24.0"

\\relative c' {
  \\key c \\major
  \\time 4/4
  c4 d e f | g a b c |
}
"""


def _button(icon: str, tooltip: str, action: str) -> Gtk.Button:
    return Gtk.Button(icon_name=icon, tooltip_text=tooltip, action_name=action)


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, default_width=800, default_height=800)

        self._build()
        style = Adw.StyleManager.get_default()
        self._style_handler = style.connect("notify::dark", self._sync_scheme)
        self._sync_scheme()

        self.buffer.set_text(TEMPLATE)
        self.buffer.set_modified(False)
        self.buffer.place_cursor(self.buffer.get_start_iter())
        self.buffer.connect("modified-changed", self._sync_title)
        self.connect("close-request", self._on_close_request)
        self._sync_title()
        self.view.grab_focus()

    # --- Construction -----------------------------------------------------

    def _build(self) -> None:
        self.title = Adw.WindowTitle()
        header = Adw.HeaderBar(title_widget=self.title)
        header.pack_start(_button("document-new-symbolic", "New Window", "app.new"))
        menu = Gio.Menu()
        section = Gio.Menu()
        section.append("_About PondLife", "app.about")
        menu.append_section(None, section)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", primary=True,
                                       tooltip_text="Main Menu", menu_model=menu))

        toolbar_view = Adw.ToolbarView(content=self._build_editor())
        toolbar_view.add_top_bar(header)
        self.toasts = Adw.ToastOverlay(child=toolbar_view)
        self.set_content(self.toasts)

    def _build_editor(self) -> Gtk.Widget:
        self.buffer = GtkSource.Buffer()
        self.view = GtkSource.View(
            buffer=self.buffer, monospace=True, show_line_numbers=True,
            highlight_current_line=True, auto_indent=True,
            insert_spaces_instead_of_tabs=True, tab_width=2,
            smart_backspace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR,
            top_margin=6, bottom_margin=6, left_margin=6, right_margin=6,
        )
        return Gtk.ScrolledWindow(child=self.view, width_request=280)

    # --- State ------------------------------------------------------------

    def _sync_title(self, *_args) -> None:
        dirty = "• " if self.buffer.get_modified() else ""
        self.title.set_title(dirty + UNTITLED)
        self.set_title(f"{UNTITLED} – PondLife")

    def _sync_scheme(self, *_args) -> None:
        dark = Adw.StyleManager.get_default().get_dark()
        manager = GtkSource.StyleSchemeManager.get_default()
        self.buffer.set_style_scheme(
            manager.get_scheme("Adwaita-dark" if dark else "Adwaita"))

    # --- Closing ----------------------------------------------------------

    def _on_close_request(self, *_args) -> bool:
        Adw.StyleManager.get_default().disconnect(self._style_handler)
        return Gdk.EVENT_PROPAGATE
