"""The syntax help sidebar: a list of LilyPond's major syntax with examples.

The list has sections to browse. A search replaces it with the entries that fit best.
"""

from gi.repository import Adw, GLib, Gtk

from .accessible import set_accessible_name
from .help_search import Found, HelpSearch
from .i18n import _, ngettext
from .syntax import SECTIONS, Entry, Section

MANUAL = "https://lilypond.org/doc/v2.24/Documentation/learning/index.html"


def _place(section: Section) -> str:
    return _("Goes inside { }") if section.in_music else _("Goes outside { }")


class SyntaxHelp(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self._index = HelpSearch()
        self.search = Gtk.SearchEntry(placeholder_text=_("Search or ask a question"),
                                      margin_top=12, margin_start=12, margin_end=12)
        set_accessible_name(self.search, _("Search Syntax"))
        self.search.connect("search-changed", self._on_search)
        self.search.connect("stop-search", lambda entry: entry.set_text(""))
        self.append(self.search)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                          margin_top=12, margin_bottom=12,
                          margin_start=12, margin_end=12)
        self._sections = self._list()
        for section in SECTIONS:
            expander = Adw.ExpanderRow(title=section.title, subtitle=_place(section))
            for entry in section.entries:
                expander.add_row(self._entry_row(entry))
            self._sections.append(expander)
        content.append(self._sections)
        self._results = self._list()
        self._results.set_visible(False)
        set_accessible_name(self._results, _("Search Results"))
        content.append(self._results)
        self._no_results = Gtk.Label(
            label=_("No results found. Try other words."),
            visible=False, wrap=True, justify=Gtk.Justification.CENTER)
        content.append(self._no_results)
        content.append(Gtk.LinkButton(uri=MANUAL, label=_("LilyPond Learning Manual")))
        self._scroller = Gtk.ScrolledWindow(
            child=content, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.append(self._scroller)

    def _list(self) -> Gtk.ListBox:
        box = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        box.add_css_class("boxed-list")
        return box

    def _on_search(self, entry) -> None:
        results = self._index.find(entry.get_text())
        self._sections.set_visible(results is None)
        self._results.set_visible(bool(results))
        self._no_results.set_visible(results == [])
        self._results.remove_all()
        for found in results or []:
            self._results.append(self._result_row(found))
        self._scroller.get_vadjustment().set_value(0)  # the best result is the first
        if results is not None:
            count = len(results)
            self.announce(
                ngettext("{count} result", "{count} results", count).format(count=count),
                Gtk.AccessibleAnnouncementPriority.MEDIUM)

    def _result_row(self, found: Found) -> Gtk.Widget:
        """An example that says where it belongs, since no section does."""
        row = self._entry_row(found.entry)
        place = GLib.markup_escape_text(f"{found.section.title} · {_place(found.section)}")
        row.set_title(f"{row.get_title()}\n<small>{place}</small>")
        return row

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
