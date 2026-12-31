"""The window that lists the keyboard shortcuts."""

from gi.repository import Gtk

from .i18n import _

# Titles with the keys, as Gtk.ShortcutsShortcut reads them: a space separates
# alternatives.
GROUPS = [
    (_("General"), [
        (_("New Window"), "<Control>n"),
        (_("Show or Hide the Syntax Help"), "F1 F9"),
        (_("Show or Hide the Page Layout"), "<Control><Shift>p"),
        (_("Main Menu"), "F10"),
        (_("Keyboard Shortcuts"), "<Control>question"),
        (_("Close Window"), "<Control>w"),
        (_("Quit"), "<Control>q"),
    ]),
    (_("File"), [
        (_("Open"), "<Control>o"),
        (_("Save"), "<Control>s"),
        (_("Save As"), "<Control><Shift>s"),
        (_("Print the Score"), "<Control>p"),
    ]),
    (_("Code"), [
        (_("Undo"), "<Control>z"),
        (_("Redo"), "<Control><Shift>z"),
        (_("List the Keywords That Fit"), "<Control>space"),
        (_("Find"), "<Control>f"),
        (_("Find and Replace"), "<Control>h"),
        (_("Next Match"), "<Control>g"),
        (_("Previous Match"), "<Control><Shift>g"),
        (_("Move to the Next Pane"), "<Control>Tab"),
    ]),
    (_("Score"), [
        (_("Previous or Next Symbol"), "Left Right"),
        (_("Symbol Above or Below"), "Up Down"),
        (_("First or Last Symbol"), "Home End"),
        (_("Go to the Code of the Symbol"), "Return"),
        (_("Refresh"), "F5 <Control>r"),
        (_("Zoom In"), "<Control>plus"),
        (_("Zoom Out"), "<Control>minus"),
        (_("Fit Width"), "<Control>0"),
    ]),
]


def shortcuts_window() -> Gtk.ShortcutsWindow:
    section = Gtk.ShortcutsSection(section_name="shortcuts", max_height=12)
    for title, shortcuts in GROUPS:
        group = Gtk.ShortcutsGroup(title=title)
        for name, keys in shortcuts:
            group.add_shortcut(Gtk.ShortcutsShortcut(title=name, accelerator=keys))
        section.add_group(group)
    window = Gtk.ShortcutsWindow(modal=True)
    window.add_section(section)
    return window
