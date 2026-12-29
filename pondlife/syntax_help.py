"""The syntax help sidebar: a list of LilyPond's major syntax with examples."""

from gi.repository import Adw, GLib, Gtk

from .syntax import SECTIONS, Entry

MANUAL = "https://lilypond.org/doc/v2.24/Documentation/learning/index.html"


class SyntaxHelp(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                          margin_top=12, margin_bottom=12,
                          margin_start=12, margin_end=12)
        sections = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        sections.add_css_class("boxed-list")
        for section in SECTIONS:
            expander = Adw.ExpanderRow(
                title=section.title,
                subtitle="Goes inside { }" if section.in_music else "Goes outside { }")
            for entry in section.entries:
                expander.add_row(self._entry_row(entry))
            sections.append(expander)
        content.append(sections)
        content.append(Gtk.LinkButton(uri=MANUAL, label="LilyPond Learning Manual"))
        self.append(Gtk.ScrolledWindow(
            child=content, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))

    def _entry_row(self, entry: Entry) -> Gtk.Widget:
        # Rows read their text as Pango markup, and examples contain < and >.
        row = Adw.ActionRow(title=GLib.markup_escape_text(entry.meaning),
                            subtitle=GLib.markup_escape_text(entry.code),
                            activatable=False)
        row.add_css_class("syntax-example")
        return row
