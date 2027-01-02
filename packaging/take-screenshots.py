#!/usr/bin/python3
"""Takes the screenshots in docs/screenshots from the running app.

Run it for each release, on a virtual screen so that the desktop has no effect:

    xvfb-run -a -s "-screen 0 2600x1800x24" packaging/take-screenshots.py
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "docs" / "screenshots"
EXAMPLE = ROOT / "examples" / "cant-help-lovin-dat-man.ly"
SCALE = 2  # sharp on high-density screens
TIMEOUT = 60  # seconds

# Before GTK loads: a fixed size, and default settings instead of the user's.
os.environ.update(GDK_SCALE=str(SCALE), GSETTINGS_BACKEND="memory",
                  GSK_RENDERER="cairo", GTK_A11Y="none", LC_ALL="C.UTF-8")
sys.path.insert(0, str(ROOT))

import pondlife.__main__  # noqa: E402, F401  (selects the library versions)
from gi.repository import Adw, Gio, GLib, Graphene, Gtk  # noqa: E402
from pondlife import __version__  # noqa: E402
from pondlife.app import Application  # noqa: E402
from pondlife.page_layout import LANDSCAPE  # noqa: E402


def save(window, name: str, popover=None) -> None:
    snapshot = Gtk.Snapshot()
    snapshot.scale(SCALE, SCALE)
    Gtk.WidgetPaintable(widget=window).snapshot(
        snapshot, window.get_width(), window.get_height())
    if popover:  # it has a surface of its own
        surface = popover.get_surface()
        inside, outside = popover.get_surface_transform(), window.get_surface_transform()
        snapshot.translate(Graphene.Point().init(
            surface.get_position_x() + inside.x - outside.x,
            surface.get_position_y() + inside.y - outside.y))
        Gtk.WidgetPaintable(widget=popover).snapshot(
            snapshot, popover.get_width(), popover.get_height())
    texture = window.get_renderer().render_texture(snapshot.to_node(), None)
    texture.save_to_png(str(OUTPUT / f"{name}.png"))


def select(window, code: str) -> None:
    start = window.text.index(code)
    buffer = window.buffer
    buffer.select_range(buffer.get_iter_at_offset(start),
                        buffer.get_iter_at_offset(start + len(code)))
    window.view.scroll_to_mark(buffer.get_insert(), 0, True, 0, 0.6)


def scenes(app):
    """Set up and save each screenshot. Yields the milliseconds to wait."""
    window = app.get_active_window()
    while not window._has_score:
        yield 100
    # The cursor would otherwise be caught at a random point of its blinking.
    window.view.set_cursor_visible(False)

    select(window, "d'4 d' d' d'8 ees'~ | ees'1 |")
    yield 1000
    save(window, "editing")

    window.menu_button.popup()
    yield 1000
    save(window, "main-menu", window.menu_button.get_popover())
    window.menu_button.popdown()
    yield 4000  # the zoom buttons, shown as the menu closes, hide again

    window.buffer.place_cursor(window.buffer.get_iter_at_offset(
        window.text.index("melody =")))
    window.find_bar.open(replace=True)
    window.find_bar.entry.set_text("ees'")
    yield 1500  # the bar slides in, and the first match is selected
    save(window, "find")
    window.find_bar.close()

    window.buffer.place_cursor(window.buffer.get_start_iter())
    window.lookup_action("syntax-help").activate(None)
    window.help.search.set_text("How do I make it get louder?")
    yield 1500  # the sidebar slides in
    save(window, "syntax-help")

    window.lookup_action("page-layout").activate(None)
    for setting, value in (("orientation", LANDSCAPE), ("bars_per_line", 4)):
        window._change_page_layout(setting, value)
    yield 1000
    while window._engraving:
        yield 100
    yield 1000  # the pages are drawn
    save(window, "page-layout")

    window.lookup_action("page-layout").activate(None)
    code = "\\paper {\n  ragged"
    window.buffer.set_text(EXAMPLE.read_text().replace(
        "harmonies =", f"{code}\n}}\n\nharmonies =", 1))
    window.buffer.place_cursor(window.buffer.get_iter_at_offset(
        window.text.index(code) + len(code)))
    window.view.scroll_to_mark(window.buffer.get_insert(), 0, True, 0, 0.4)
    yield 1500
    while window._engraving:
        yield 100
    window.completion.open()
    yield 1000
    save(window, "completion", window.completion.popover)


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    done = False
    app = Application()
    app.set_flags(app.get_flags() | Gio.ApplicationFlags.NON_UNIQUE)

    def advance(steps) -> bool:
        nonlocal done
        try:
            GLib.timeout_add(next(steps), advance, steps)
        except StopIteration:
            done = True
            app.quit()
        except BaseException:
            app.quit()
            raise
        return GLib.SOURCE_REMOVE

    def opened(*_args) -> None:
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_LIGHT)
        GLib.timeout_add(500, advance, scenes(app))

    app.connect_after("open", opened)
    GLib.timeout_add_seconds(TIMEOUT, app.quit)
    # A home folder of its own keeps the user's paths out of the title bar.
    with tempfile.TemporaryDirectory() as home:
        os.environ["HOME"] = home
        folder = Path(home, "Music")
        folder.mkdir()
        app.run(["pondlife", shutil.copy(EXAMPLE, folder)])
    if not done:
        print("The screenshots were not taken", file=sys.stderr)
        return 1
    (OUTPUT / "VERSION").write_text(__version__ + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
