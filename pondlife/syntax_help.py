"""The syntax help sidebar: a list of LilyPond's major syntax with examples."""

from gi.repository import Adw, GLib, Gtk

from .accessible import set_accessible_name
from .i18n import _
from .syntax import SECTIONS, Entry

MANUAL = "https://lilypond.org/doc/v2.24/Documentation/learning/index.html"


class SyntaxHelp(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self._sections = []  # (expander, [(row, searchable text)])
        self.search = Gtk.SearchEntry(placeholder_text=_("Search syntax"),
                                      margin_top=12, margin_start=12, margin_end=12)
        set_accessible_name(self.search, _("Search Syntax"))
        self.search.connect("search-changed", self._on_search)
        self.search.connect("stop-search", lambda entry: entry.set_text(""))
        self.append(self.search)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                          margin_top=12, margin_bottom=12,
                          margin_start=12, margin_end=12)
        sections = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        sections.add_css_class("boxed-list")
        for section in SECTIONS:
            expander = Adw.ExpanderRow(
                title=section.title,
                subtitle=_("Goes inside { }") if section.in_music else _("Goes outside { }"))
            rows = []
            for entry in section.entries:
                row = self._entry_row(entry)
                expander.add_row(row)
                text = f"{section.title} {entry.meaning} {entry.code}"
                rows.append((row, text.casefold()))
            self._sections.append((expander, rows))
            sections.append(expander)
        content.append(sections)
        self._no_results = Gtk.Label(label=_("No Results Found"), visible=False)
        content.append(self._no_results)
        content.append(Gtk.LinkButton(uri=MANUAL, label=_("LilyPond Learning Manual")))
        self.append(Gtk.ScrolledWindow(
            child=content, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))

    def _on_search(self, entry) -> None:
        """Show the examples that contain every word, and open their sections."""
        words = entry.get_text().casefold().split()
        found = False
        for expander, rows in self._sections:
            matches = 0
            for row, text in rows:
                match = all(word in text for word in words)
                row.set_visible(match)
                matches += match
            expander.set_visible(matches > 0)
            expander.set_expanded(bool(words) and matches > 0)
            found = found or matches > 0
        self._no_results.set_visible(not found)

    def _entry_row(self, entry: Entry) -> Gtk.Widget:
        # Rows read their text as Pango markup, and examples contain < and >.
        row = Adw.ActionRow(title=GLib.markup_escape_text(entry.meaning),
                            subtitle=GLib.markup_escape_text(entry.code),
                            activatable=False)
        row.add_css_class("syntax-example")
        copy = Gtk.Button(icon_name="edit-copy-symbolic", tooltip_text=_("Copy"),
                          valign=Gtk.Align.CENTER)
        copy.add_css_class("flat")
        copy.connect("clicked", self._copy, entry.code)
        row.add_suffix(copy)
        return row

    def _copy(self, _button, code: str) -> None:
        self.get_clipboard().set(code)
        self.get_root().toasts.add_toast(Adw.Toast(title=_("Copied to clipboard")))
