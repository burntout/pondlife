from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, Gtk, GtkSource

from . import APP_ID, __version__
from .i18n import _
from .window import Window

DATA = Path(__file__).parent / "data"

ACCELS = {
    "app.new": ["<Control>n"],
    "app.quit": ["<Control>q"],
    "win.open": ["<Control>o"],
    "win.save": ["<Control>s"],
    "win.save-as": ["<Control><Shift>s"],
    "win.print": ["<Control>p"],
    "win.find": ["<Control>f"],
    "win.replace": ["<Control>h"],
    "win.find-next": ["<Control>g"],
    "win.find-previous": ["<Control><Shift>g"],
    "win.page-layout": ["<Control><Shift>p"],
    "win.syntax-help": ["F1", "F9"],
    "win.show-help-overlay": ["<Control>question"],
    "win.render": ["F5", "<Control>r"],
    "win.zoom-in": ["<Control>plus", "<Control>equal", "<Control>KP_Add"],
    "win.zoom-out": ["<Control>minus", "<Control>KP_Subtract"],
    "win.zoom-fit": ["<Control>0"],
    "window.close": ["<Control>w"],
}


class Application(Adw.Application):
    def __init__(self):
        super().__init__(
            application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN
        )
        GLib.set_application_name("PondLife")

    def do_startup(self):
        Adw.Application.do_startup(self)
        GtkSource.init()
        GtkSource.LanguageManager.get_default().append_search_path(str(DATA))
        css = Gtk.CssProvider()
        css.load_from_path(str(DATA / "style.css"))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        for name, handler in {
            "new": lambda *_: Window(self).present(),
            "about": self._about,
            "quit": self._quit,
        }.items():
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", handler)
            self.add_action(action)
        for action, keys in ACCELS.items():
            self.set_accels_for_action(action, keys)

    def do_activate(self):
        (self.get_active_window() or Window(self)).present()

    def do_open(self, files, _count, _hint):
        for file in files:
            self.open_file(file)

    def open_file(self, file: Gio.File) -> None:
        """Show an already open file, reuse a blank window, or open a new one."""
        windows = [w for w in self.get_windows() if isinstance(w, Window)]
        for window in windows:
            if window.location and window.location.equal(file):
                window.present()
                return
        window = next((w for w in windows if w.is_blank), None) or Window(self)
        window.load(file)
        window.present()

    def _quit(self, *_args):
        # close() rather than quit(), so that each window can ask about changes.
        for window in self.get_windows():
            window.close()

    def _about(self, *_args):
        Adw.AboutDialog(
            application_name="PondLife",
            application_icon=APP_ID,
            version=__version__,
            comments=_("Edit LilyPond files with a live score preview"),
        ).present(self.get_active_window())
