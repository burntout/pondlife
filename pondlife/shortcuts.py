"""The window that lists the keyboard shortcuts."""

from gi.repository import Gtk

# Titles with the keys, as Gtk.ShortcutsShortcut reads them: a space separates
# alternatives.
GROUPS = [
    ("General", [
        ("New Window", "<Control>n"),
        ("Show or Hide the Syntax Help", "F1 F9"),
        ("Main Menu", "F10"),
        ("Keyboard Shortcuts", "<Control>question"),
        ("Close Window", "<Control>w"),
        ("Quit", "<Control>q"),
    ]),
    ("File", [
        ("Open", "<Control>o"),
        ("Save", "<Control>s"),
        ("Save As", "<Control><Shift>s"),
        ("Print the Score", "<Control>p"),
    ]),
    ("Code", [
        ("Undo", "<Control>z"),
        ("Redo", "<Control><Shift>z"),
        ("Find", "<Control>f"),
        ("Find and Replace", "<Control>h"),
        ("Next Match", "<Control>g"),
        ("Previous Match", "<Control><Shift>g"),
        ("Move to the Next Pane", "<Control>Tab"),
    ]),
    ("Score", [
        ("Previous or Next Symbol", "Left Right"),
        ("Symbol Above or Below", "Up Down"),
        ("First or Last Symbol", "Home End"),
        ("Go to the Code of the Symbol", "Return"),
        ("Refresh", "F5 <Control>r"),
        ("Zoom In", "<Control>plus"),
        ("Zoom Out", "<Control>minus"),
        ("Fit Width", "<Control>0"),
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
