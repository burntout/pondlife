from gi.repository import Adw, Gio, GLib, GtkSource

from . import APP_ID, __version__
from .window import Window

ACCELS = {
    "app.new": ["<Control>n"],
    "app.quit": ["<Control>q"],
    "window.close": ["<Control>w"],
}


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        GLib.set_application_name("PondLife")

    def do_startup(self):
        Adw.Application.do_startup(self)
        GtkSource.init()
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

    def _quit(self, *_args):
        # close() rather than quit(), so that each window can clean up.
        for window in self.get_windows():
            window.close()

    def _about(self, *_args):
        Adw.AboutDialog(
            application_name="PondLife",
            application_icon=APP_ID,
            version=__version__,
            comments="Edit LilyPond files",
        ).present(self.get_active_window())
