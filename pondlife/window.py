"""The main window: source editor on the left, engraved score on the right."""

import os

from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk, GtkSource, Pango

from . import page_layout
from .accessible import set_accessible_description, set_accessible_name
from .completion_popup import CompletionPopup
from .diagnostics import Diagnostic
from .engraver import Engraver, Result
from .find_bar import FindBar
from .i18n import _, ngettext
from .links import Link
from .overlay_controls import OverlayControls
from .page_layout_panel import PageLayoutPanel
from .preview import ScorePreview
from .printing import ScorePrint
from .selection import SymbolIndex
from .shortcuts import shortcuts_window
from .snapshot import Snapshot
from .spans import offset_of, symbol_span
from .syntax_help import SyntaxHelp

RENDER_DELAY_MS = 500
SPINNER_DELAY_MS = 1000  # quick runs show no spinner, which would only distract
UNTITLED = "Untitled.ly"
TEMPLATE = """\\version "2.24.0"

\\relative c' {
  \\key c \\major
  \\time 4/4
  c4 d e f | g a b c |
}
"""


def _main_menu() -> Gio.Menu:
    menu = Gio.Menu()
    section = Gio.Menu()
    section.append(_("_Open…"), "win.open")
    section.append(_("Save _As…"), "win.save-as")
    section.append(_("_Print…"), "win.print")
    section.append(_("_Refresh Score"), "win.render")
    menu.append_section(None, section)
    section = Gio.Menu()
    section.append(_("_Find…"), "win.find")
    section.append(_("Find and R_eplace…"), "win.replace")
    menu.append_section(None, section)
    section = Gio.Menu()
    section.append(_("Page _Layout"), "win.page-layout")
    menu.append_section(None, section)
    section = Gio.Menu()
    section.append(_("_Syntax Help"), "win.syntax-help")
    section.append(_("_Keyboard Shortcuts"), "win.show-help-overlay")
    section.append(_("_About PondLife"), "app.about")
    menu.append_section(None, section)
    return menu


def _button(icon: str, tooltip: str, action: str) -> Gtk.Button:
    return Gtk.Button(icon_name=icon, tooltip_text=tooltip, action_name=action)


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, default_width=1200, default_height=800,
                         width_request=600, height_request=300)
        self.source_file = GtkSource.File()
        self._timer = 0
        self._engraving = False
        self._spinner_timer = 0
        self._monitor = None
        self._disk_tag = None  # version of the file that the buffer is based on
        self._loading = False
        self._saving = False
        self._has_score = False
        self._up_to_date = False  # whether the last run succeeded
        self._print_pending = False  # print once the current run ends
        self._sent = Snapshot()  # the text given to the current or latest run
        self._shown = Snapshot()  # the text that the visible score was made from
        self._symbols = SymbolIndex([], self._shown)  # of the visible score
        self._selection_id = 0
        self._selection_moved = False  # by the user, and not by a new score
        self._length = 0  # of the text, in characters
        self._last_toast: Adw.Toast | None = None
        self._diagnostics: list[Diagnostic] = []
        self._problem_summary = _("No problems")  # as last announced
        self._allowed: list[str] = []  # folders that this score may also read
        self._blocked = ""  # folder that the user is being asked about
        self._engraver = Engraver(self._on_engraved)

        self._build()
        self._add_actions()
        style = Adw.StyleManager.get_default()
        self._style_handler = style.connect("notify::dark", self._sync_scheme)
        self._contrast_handler = style.connect(
            "notify::high-contrast", lambda *_: self.preview.redraw())
        self._sync_scheme()

        self.buffer.set_text(TEMPLATE)
        self.buffer.set_modified(False)
        self.buffer.place_cursor(self.buffer.get_start_iter())
        self._length = self.buffer.get_char_count()
        self.buffer.connect_after("insert-text", self._on_inserted)
        self.buffer.connect("delete-range", self._on_deleting)
        self.buffer.connect("changed", self._on_changed)
        # The second signal covers a selection that ends because it was deleted.
        self.buffer.connect("mark-set", self._on_mark_set)
        self.buffer.connect("notify::has-selection", self._queue_selection)
        self.buffer.connect("modified-changed", self._sync_title)
        self.connect("close-request", self._on_close_request)
        self._sync_title()
        self.render()
        self.view.grab_focus()

    # --- Construction -----------------------------------------------------

    def _build(self) -> None:
        self.title = Adw.WindowTitle()
        header = Adw.HeaderBar(title_widget=self.title)
        header.pack_start(_button("document-open-symbolic", _("Open"), "win.open"))
        header.pack_start(_button("document-new-symbolic", _("New Window"), "app.new"))
        self.menu_button = Gtk.MenuButton(
            icon_name="open-menu-symbolic", primary=True, tooltip_text=_("Main Menu"),
            menu_model=_main_menu())
        header.pack_end(self.menu_button)
        header.pack_end(_button("document-save-symbolic", _("Save"), "win.save"))
        header.pack_end(_button("document-print-symbolic", _("Print"), "win.print"))
        header.pack_end(Gtk.ToggleButton(
            icon_name="help-browser-symbolic", tooltip_text=_("Syntax Help"),
            action_name="win.syntax-help"))
        header.pack_end(Gtk.ToggleButton(
            icon_name="document-page-setup-symbolic", tooltip_text=_("Page Layout"),
            action_name="win.page-layout"))

        self.banner = Adw.Banner(title=_("The file has changed on disk"),
                                 button_label=_("Reload"))
        self.banner.connect("button-clicked", lambda *_: self.load(self.location))

        # No markup, since the folder's name goes into the title.
        self.allow_banner = Adw.Banner(button_label=_("Allow"), use_markup=False)
        self.allow_banner.connect("button-clicked", self._on_allow)

        paned = Gtk.Paned(position=560, shrink_start_child=False,
                          shrink_end_child=False,
                          start_child=self._build_editor(),
                          end_child=self._build_preview())
        self.help = SyntaxHelp()
        self.page_layout = PageLayoutPanel(self._change_page_layout)
        self.sidebar = Gtk.Stack()
        self.sidebar.add_named(self.help, "syntax-help")
        self.sidebar.add_named(self.page_layout, "page-layout")
        self.split = Adw.OverlaySplitView(
            content=paned, sidebar=self.sidebar, show_sidebar=False,
            sidebar_position=Gtk.PackType.END, max_sidebar_width=360)
        self.split.connect("notify::show-sidebar", self._sync_sidebar)
        # A narrow window has no room for a third column, so the sidebar
        # then covers part of the score.
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 960sp"))
        narrow.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(narrow)

        toolbar_view = Adw.ToolbarView(content=self.split)
        toolbar_view.add_top_bar(header)
        toolbar_view.add_top_bar(self.banner)
        toolbar_view.add_top_bar(self.allow_banner)
        self.toasts = Adw.ToastOverlay(child=toolbar_view)
        self.set_content(self.toasts)

    def _build_editor(self) -> Gtk.Widget:
        language = GtkSource.LanguageManager.get_default().get_language("lilypond")
        self.buffer = GtkSource.Buffer(language=language)
        # A tag changes neither the text nor the undo history.
        self.highlight = self.buffer.create_tag(
            "clicked-symbol", background="#f9f06b", foreground="#241f31",
            underline=Pango.Underline.SINGLE)  # not everyone sees the colour
        self.highlight_mark = self.buffer.create_mark(
            None, self.buffer.get_start_iter(), True)
        self.view = GtkSource.View(
            buffer=self.buffer, monospace=True, show_line_numbers=True,
            show_line_marks=True, highlight_current_line=True, auto_indent=True,
            insert_spaces_instead_of_tabs=True, tab_width=2,
            smart_backspace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR,
            top_margin=6, bottom_margin=6, left_margin=6, right_margin=6,
        )
        set_accessible_name(self.view, _("LilyPond Code"))
        self.completion = CompletionPopup(self.view)
        for severity, icon in (("error", "dialog-error-symbolic"),
                               ("warning", "dialog-warning-symbolic")):
            attributes = GtkSource.MarkAttributes(icon_name=icon)
            attributes.connect("query-tooltip-text", self._mark_tooltip)
            self.view.set_mark_attributes(severity, attributes, 0)

        self.problems = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        set_accessible_name(self.problems, _("Problems"))
        self.problems.connect("row-activated", self._on_problem_activated)
        problem_scroller = Gtk.ScrolledWindow(
            child=self.problems, propagate_natural_height=True,
            max_content_height=160, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.problem_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                     visible=False)
        self.problem_panel.append(Gtk.Separator())
        self.problem_panel.append(problem_scroller)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, width_request=280)
        self.find_bar = FindBar(self.view)
        box.append(self.find_bar)
        box.append(Gtk.ScrolledWindow(child=self.view, vexpand=True))
        box.append(self.problem_panel)
        return box

    def _build_preview(self) -> Gtk.Widget:
        self.preview = ScorePreview()
        self.preview.connect("clicked", self._on_score_clicked)
        self.preview.connect("moved", self._on_score_moved)
        self.preview.connect("chosen", self._on_symbol_chosen)
        self.placeholder = Adw.StatusPage()
        self.stack = Gtk.Stack(width_request=280)
        self.stack.add_named(self.placeholder, "placeholder")
        self.stack.add_named(self.preview, "score")

        zoom = OverlayControls(self.stack)
        for button in (
            _button("zoom-out-symbolic", _("Zoom Out"), "win.zoom-out"),
            _button("zoom-fit-best-symbolic", _("Fit Width"), "win.zoom-fit"),
            _button("zoom-in-symbolic", _("Zoom In"), "win.zoom-in"),
        ):
            button.add_css_class("osd")
            zoom.append(button)
        self.stack.bind_property(
            "visible-child-name", zoom, "visible", GObject.BindingFlags.SYNC_CREATE,
            lambda _binding, name: name == "score")
        overlay = Gtk.Overlay(child=self.stack)
        overlay.add_overlay(zoom)
        self.spinner = Gtk.Spinner(tooltip_text=_("Engraving"), visible=False,
                                   halign=Gtk.Align.END, valign=Gtk.Align.START,
                                   margin_end=24, margin_top=24)
        for name in ("osd", "score-spinner"):
            self.spinner.add_css_class(name)
        overlay.add_overlay(self.spinner)
        return overlay

    def _add_actions(self) -> None:
        for name, handler in {
            "open": self._choose_open,
            "save": lambda: self.save(),
            "save-as": lambda: self.save_as(),
            "print": self.print_score,
            "render": self.render,
            "find": lambda: self.find_bar.open(replace=False),
            "replace": lambda: self.find_bar.open(replace=True),
            "find-next": self.find_bar.find_next,
            "find-previous": self.find_bar.find_previous,
            "find-close": self.find_bar.close,
            "zoom-in": lambda: self.preview.zoom_by(1.2),
            "zoom-out": lambda: self.preview.zoom_by(1 / 1.2),
            "zoom-fit": self.preview.zoom_fit,
        }.items():
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda *_, run=handler: run())
            self.add_action(action)
        self.stack.bind_property(
            "visible-child-name", self.lookup_action("print"), "enabled",
            GObject.BindingFlags.SYNC_CREATE,
            lambda _binding, name: name == "score")
        self.set_help_overlay(shortcuts_window())  # adds win.show-help-overlay
        for name in ("syntax-help", "page-layout"):
            action = Gio.SimpleAction.new_stateful(
                name, None, GLib.Variant.new_boolean(False))
            action.connect("activate", self._toggle_sidebar)
            self.add_action(action)

    def _toggle_sidebar(self, action, _parameter) -> None:
        """Show the action's page of the sidebar, or hide the sidebar if it shows it."""
        show = not action.get_state().get_boolean()
        if show:
            self.sidebar.set_visible_child_name(action.get_name())
        if self.split.get_show_sidebar() == show:
            self._sync_sidebar()  # from one page to the other
        else:
            self.split.set_show_sidebar(show)

    def _sync_sidebar(self, *_args) -> None:
        shown = (self.sidebar.get_visible_child_name()
                 if self.split.get_show_sidebar() else None)
        for name in ("syntax-help", "page-layout"):
            self.lookup_action(name).set_state(GLib.Variant.new_boolean(name == shown))
        if shown == "syntax-help":
            self.help.search.grab_focus()
        elif shown == "page-layout":
            self.page_layout.focus()
        else:
            self.view.grab_focus()

    # --- State ------------------------------------------------------------

    @property
    def location(self) -> Gio.File | None:
        return self.source_file.get_location()

    @property
    def text(self) -> str:
        return self.buffer.get_text(*self.buffer.get_bounds(), True)

    @property
    def is_blank(self) -> bool:
        return (self.location is None and not self.buffer.get_modified()
                and not self._loading)

    @property
    def file_name(self) -> str:
        return self.location.get_basename() if self.location else UNTITLED

    def _sync_title(self, *_args) -> None:
        dirty = "• " if self.buffer.get_modified() else ""
        self.title.set_title(dirty + self.file_name)
        folder = self.location.get_parent() if self.location else None
        path = folder.get_parse_name() if folder else ""
        home = GLib.get_home_dir()
        if path == home or path.startswith(home + "/"):
            path = "~" + path[len(home):]
        self.title.set_subtitle(path)
        self.set_title(f"{self.file_name} – PondLife")

    def _sync_scheme(self, *_args) -> None:
        dark = Adw.StyleManager.get_default().get_dark()
        manager = GtkSource.StyleSchemeManager.get_default()
        self.buffer.set_style_scheme(
            manager.get_scheme("Adwaita-dark" if dark else "Adwaita"))

    def _error(self, heading: str, error: GLib.Error) -> None:
        dialog = Adw.AlertDialog(heading=heading, body=error.message)
        dialog.add_response("close", _("_Close"))
        dialog.present(self)

    # --- Page layout ------------------------------------------------------

    def _change_page_layout(self, setting: str, value) -> None:
        edits = page_layout.changes(self.text, setting, value)
        self.buffer.begin_user_action()  # one step to undo
        for edit in reversed(edits):  # so that the earlier offsets stay valid
            self.buffer.delete(self.buffer.get_iter_at_offset(edit.start),
                               self.buffer.get_iter_at_offset(edit.end))
            self.buffer.insert(self.buffer.get_iter_at_offset(edit.start), edit.text)
        self.buffer.end_user_action()
        self.page_layout.update(page_layout.read(self.text))

    # --- Engraving --------------------------------------------------------

    def _on_changed(self, *_args) -> None:
        self._clear_highlight()
        if self._loading:
            return
        self._stop_timer()
        self._timer = GLib.timeout_add(RENDER_DELAY_MS, self.render)

    def _on_inserted(self, buffer, end, _text, _size) -> None:
        # The signal's text can run on past the part that was inserted, so the
        # length comes from the buffer.
        added = buffer.get_char_count() - self._length
        self._record_edit(end.get_offset() - added, 0, added)

    def _on_deleting(self, _buffer, start, end) -> None:
        first, last = sorted((start.get_offset(), end.get_offset()))
        self._record_edit(first, last - first, 0)

    def _record_edit(self, offset: int, removed: int, added: int) -> None:
        self._length += added - removed
        self._shown.record(offset, removed, added)
        if self._sent is not self._shown:
            self._sent.record(offset, removed, added)

    def _stop_timer(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def render(self) -> bool:
        self._stop_timer()
        self.page_layout.update(page_layout.read(self.text))
        missing = Engraver.missing_program()
        if missing:
            name = {"lilypond": "LilyPond", "bubblewrap": "Bubblewrap"}[missing]
            self._show_placeholder(
                "dialog-warning-symbolic", _("{name} Is Not Installed").format(name=name),
                _("Install the “{package}” package, then press F5.").format(
                    package=missing))
            return GLib.SOURCE_REMOVE
        folder = self.location.get_parent() if self.location else None
        self._set_engraving(True)
        self._sent = Snapshot(self.text)
        self._engraver.start(self._sent.text, self.file_name,
                             folder.get_path() if folder else None,
                             self._allowed)
        return GLib.SOURCE_REMOVE

    def _set_engraving(self, engraving: bool) -> None:
        self._engraving = engraving
        if engraving:
            if not self._spinner_timer:
                self._spinner_timer = GLib.timeout_add(
                    SPINNER_DELAY_MS, self._show_spinner)
            return
        if self._spinner_timer:
            GLib.source_remove(self._spinner_timer)
            self._spinner_timer = 0
        self.spinner.stop()
        self.spinner.set_visible(False)

    def _show_spinner(self) -> bool:
        self._spinner_timer = 0
        self.spinner.set_visible(True)
        self.spinner.start()
        return GLib.SOURCE_REMOVE

    def _on_engraved(self, result: Result) -> None:
        self._set_engraving(False)
        self._up_to_date = result.ok
        self._show_problems(result.diagnostics)
        self._ask_to_allow(result.blocked)
        # LilyPond often emits a mangled score for text that has an error, which
        # is the normal state halfway through typing. Keep the last good score
        # then, and show the partial one only when there is nothing better.
        if result.pdfs and (result.ok or not self._has_score):
            self.preview.show_pdfs(result.pdfs)
            self._sent.source = result.source
            self._shown = self._sent
            self._symbols = SymbolIndex(self.preview.links, self._shown)
            self._queue_selection()
            self.stack.set_visible_child_name("score")
            self._has_score = result.ok
        elif result.ok:
            self._has_score = False
            self._show_placeholder(
                "audio-x-generic-symbolic", _("No Score"),
                _("This file does not produce any printed music."))
        elif not self._has_score and self.stack.get_visible_child_name() != "score":
            self._show_placeholder(
                "dialog-error-symbolic", _("Could Not Engrave the Score"),
                _("The problems are listed below the editor."))
        if self._print_pending:
            self._print_pending = False
            self.print_score()

    def _ask_to_allow(self, folders: list[str]) -> None:
        self._blocked = folders[0] if folders else ""
        if folders:
            # The real location, in case the path leads through a link.
            real = GLib.filename_display_name(os.path.realpath(folders[0]))
            self.allow_banner.set_title(
                _("This score includes a file from another folder. "
                  "Allow it to read “{folder}”?").format(folder=real))
        self.allow_banner.set_revealed(bool(folders))

    def _on_allow(self, _banner) -> None:
        if self._blocked:
            self._allowed.append(self._blocked)
            self._ask_to_allow([])
            self.render()

    def _show_placeholder(self, icon: str, title: str, description: str) -> None:
        self.placeholder.set_icon_name(icon)
        self.placeholder.set_title(title)
        self.placeholder.set_description(description)
        self.stack.set_visible_child_name("placeholder")

    # --- From the score to the code ---------------------------------------

    def _code_of(self, link: Link) -> tuple[tuple[int, int] | None, str]:
        """Where the code of a symbol is now, or else a reason why it is not there."""
        if link.file != self._shown.source:
            name = GLib.filename_display_basename(link.file)
            return None, _("This comes from another file, “{name}”").format(name=name)
        start = offset_of(self._shown.text, link.line, link.character)
        if start is None:
            return None, _("This symbol has no code")  # the score made up the link
        span = self._shown.current_span(*symbol_span(self._shown.text, start))
        return span, "" if span else _("The code for this symbol has been deleted")

    def _on_score_clicked(self, _preview, link: Link | None) -> None:
        self._clear_highlight()
        if link is None:
            return
        span, problem = self._code_of(link)
        if span:
            self._highlight(*span)
        else:
            self._toast(problem)

    def _on_symbol_chosen(self, preview, link: Link) -> None:
        """Go to the code, since a highlight alone is no use without seeing it."""
        self._on_score_clicked(preview, link)
        span, _problem = self._code_of(link)
        if span:
            self.buffer.place_cursor(self.buffer.get_iter_at_offset(span[0]))
            self.view.grab_focus()

    def _on_score_moved(self, preview, link: Link) -> None:
        """Read out the code, which is all that is known about a symbol."""
        span, description = self._code_of(link)
        if span:
            start, end = map(self.buffer.get_iter_at_offset, span)
            code = self.buffer.get_text(start, end, True)
            description = _("{code}, line {line}").format(
                code=code, line=start.get_line() + 1)
        preview.announce(description, Gtk.AccessibleAnnouncementPriority.MEDIUM)

    def _highlight(self, start: int, end: int) -> None:
        # Above the syntax colours, which GtkSourceView adds as it needs them.
        self.highlight.set_priority(self.buffer.get_tag_table().get_size() - 1)
        first = self.buffer.get_iter_at_offset(start)
        self.buffer.apply_tag(self.highlight, first,
                              self.buffer.get_iter_at_offset(end))
        self.buffer.move_mark(self.highlight_mark, first)
        self.view.scroll_to_mark(self.highlight_mark, 0.1, False, 0, 0)

    def _clear_highlight(self) -> None:
        self.buffer.remove_tag(self.highlight, *self.buffer.get_bounds())

    # --- From the code to the score ---------------------------------------

    def _on_mark_set(self, buffer, _position, mark) -> None:
        if mark in (buffer.get_insert(), buffer.get_selection_bound()):
            self._selection_moved = True
            self._queue_selection()

    def _queue_selection(self, *_args) -> None:
        # One change of selection moves two marks, so wait until it is complete.
        if not self._selection_id:
            self._selection_id = GLib.idle_add(self._show_selection)

    def _show_selection(self) -> bool:
        self._selection_id = 0
        bounds = self.buffer.get_selection_bounds()
        symbols = self._symbols.symbols_in(
            *(position.get_offset() for position in bounds)) if bounds else []
        self.preview.highlight(symbols)
        count = len(symbols)
        set_accessible_description(
            self.preview,
            ngettext("{count} highlighted symbol", "{count} highlighted symbols",
                     count).format(count=count) if count else "")
        if self._selection_moved:
            self._selection_moved = False
            self.preview.reveal(symbols)
        return GLib.SOURCE_REMOVE

    def _toast(self, title: str) -> None:
        # No markup, since the title can contain a file's name.
        if self._last_toast:
            self._last_toast.dismiss()  # toasts would otherwise queue up
        self._last_toast = Adw.Toast(title=title, use_markup=False, timeout=3)
        self.toasts.add_toast(self._last_toast)

    # --- Printing ---------------------------------------------------------

    def print_score(self) -> None:
        if self._loading or self._timer or self._engraving:
            # The preview does not show the latest edits yet.
            self._print_pending = True
        elif self.stack.get_visible_child_name() != "score":
            pass  # the placeholder says why there is nothing to print
        elif self._up_to_date:
            self._open_print_dialog()
        else:
            self._confirm_print()

    def _confirm_print(self) -> None:
        dialog = Adw.AlertDialog(
            heading=_("Print the Score as Shown?"),
            body=_("The text has an error, so the score on screen may be incomplete "
                   "or lack your latest changes. "
                   "The problems are listed below the editor."))
        dialog.add_response("cancel", _("_Cancel"))
        dialog.add_response("print", _("_Print"))
        dialog.connect("response", lambda _d, response: response == "print"
                       and self._open_print_dialog())
        dialog.present(self)

    def _open_print_dialog(self) -> None:
        def done(operation, result):
            if result == Gtk.PrintOperationResult.ERROR:
                try:
                    operation.get_error()
                except GLib.Error as error:
                    self._error(_("Could Not Print the Score"), error)

        operation = ScorePrint(self.preview.pages, self.file_name)
        operation.connect("done", done)
        try:
            operation.run(Gtk.PrintOperationAction.PRINT_DIALOG, self)
        except GLib.Error:
            pass  # "done" has reported it

    # --- Problems ---------------------------------------------------------

    def _in_this_file(self, item: Diagnostic) -> bool:
        return item.line is not None and item.file == self.file_name

    def _show_problems(self, items: list[Diagnostic]) -> None:
        self._diagnostics = items
        self.buffer.remove_source_marks(*self.buffer.get_bounds(), None)
        self.problems.remove_all()
        for item in items:
            where = ""
            if item.line is not None:
                where = _("Line {line}").format(line=item.line)
                if self._in_this_file(item):
                    _found, position = self.buffer.get_iter_at_line(item.line - 1)
                    self.buffer.create_source_mark(None, item.severity, position)
                else:
                    where = _("{file}, line {line}").format(
                        file=item.file, line=item.line)
            row = Gtk.Box(spacing=12, margin_top=6, margin_bottom=6,
                          margin_start=12, margin_end=12)
            icon = Gtk.Image(icon_name=f"dialog-{item.severity}-symbolic")
            icon.add_css_class(item.severity)
            row.append(icon)
            row.append(Gtk.Label(label=item.message, xalign=0, hexpand=True,
                                 wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR))
            place = Gtk.Label(label=where)
            place.add_css_class("dim-label")
            row.append(place)
            row = Gtk.ListBoxRow(child=row, activatable=self._in_this_file(item))
            # Otherwise only the icon tells an error from a warning.
            kind = {"error": _("Error"), "warning": _("Warning")}[item.severity]
            set_accessible_name(
                row, ", ".join(filter(None, (kind, item.message, where))))
            self.problems.append(row)
        self.problem_panel.set_visible(bool(items))
        self._announce_problems()

    def _announce_problems(self) -> None:
        """Tell screen readers the number of problems, but only when it changes."""
        kinds = [item.severity for item in self._diagnostics]
        errors, warnings = kinds.count("error"), kinds.count("warning")
        parts = []
        if errors:
            parts.append(ngettext(
                "{count} error", "{count} errors", errors).format(count=errors))
        if warnings:
            parts.append(ngettext(
                "{count} warning", "{count} warnings", warnings).format(count=warnings))
        summary = ", ".join(parts) or _("No problems")
        if summary != self._problem_summary:
            self._problem_summary = summary
            self.announce(summary, Gtk.AccessibleAnnouncementPriority.MEDIUM)

    def _mark_tooltip(self, _attributes, mark) -> str:
        line = self.buffer.get_iter_at_mark(mark).get_line() + 1
        return "\n".join(d.message for d in self._diagnostics
                         if self._in_this_file(d) and d.line == line)

    def _on_problem_activated(self, _list, row) -> None:
        item = self._diagnostics[row.get_index()]
        _found, position = self.buffer.get_iter_at_line(item.line - 1)
        for _step in range((item.column or 1) - 1):
            if position.ends_line():
                break
            position.forward_char()
        self.buffer.place_cursor(position)
        self.view.scroll_to_mark(self.buffer.get_insert(), 0.2, False, 0, 0)
        self.view.grab_focus()

    # --- Files ------------------------------------------------------------

    def _dialog(self, title: str) -> Gtk.FileDialog:
        lilypond = Gtk.FileFilter(name=_("LilyPond Files"))
        for suffix in ("ly", "ily", "lyi"):
            lilypond.add_suffix(suffix)
        everything = Gtk.FileFilter(name=_("All Files"))
        everything.add_pattern("*")
        filters = Gio.ListStore(item_type=Gtk.FileFilter)
        filters.append(lilypond)
        filters.append(everything)
        dialog = Gtk.FileDialog(title=title, filters=filters)
        if self.location:
            dialog.set_initial_folder(self.location.get_parent())
        return dialog

    def _choose_open(self) -> None:
        def chosen(dialog, result):
            try:
                file = dialog.open_finish(result)
            except GLib.Error:
                return  # dismissed
            self.get_application().open_file(file)

        self._dialog(_("Open")).open(self, None, chosen)

    def load(self, file: Gio.File) -> None:
        self._loading = True
        self._print_pending = False
        self._stop_timer()
        self._engraver.cancel()
        source = GtkSource.File(location=file)
        cursor_line = self.buffer.get_iter_at_mark(self.buffer.get_insert()).get_line()
        reloading = bool(self.location and self.location.equal(file))

        def loaded(loader, result):
            self._loading = False
            try:
                loader.load_finish(result)
            except GLib.Error as error:
                self._set_engraving(False)
                self._print_pending = False
                self._error(_("Could Not Open “{name}”").format(
                    name=file.get_basename()), error)
                return
            self.source_file = source
            if not reloading:
                self._has_score = False
                self._allowed.clear()
                self._ask_to_allow([])
                self.preview.get_vadjustment().set_value(0)
            _found, position = self.buffer.get_iter_at_line(cursor_line if reloading else 0)
            self.buffer.place_cursor(position)
            self.buffer.set_modified(False)
            self.banner.set_revealed(False)
            self._watch_file()
            self._sync_title()
            self.render()

        GtkSource.FileLoader(buffer=self.buffer, file=source).load_async(
            GLib.PRIORITY_DEFAULT, None, None, None, loaded)

    def save(self, then=None) -> None:
        if self.location:
            self._write(self.location, then)
        else:
            self.save_as(then)

    def save_as(self, then=None) -> None:
        def chosen(dialog, result):
            try:
                file = dialog.save_finish(result)
            except GLib.Error:
                return  # dismissed
            self._write(file, then)

        dialog = self._dialog(_("Save As"))
        dialog.set_initial_name(self.file_name)
        dialog.save(self, None, chosen)

    def _write(self, target: Gio.File, then=None, overwrite: bool = False) -> None:
        moved = not (self.location and self.location.equal(target))
        saver = GtkSource.FileSaver.new_with_target(
            self.buffer, self.source_file, target)
        if overwrite:
            saver.set_flags(GtkSource.FileSaverFlags.IGNORE_MODIFICATION_TIME)

        def saved(saver, result):
            self._saving = False
            try:
                saver.save_finish(result)
            except GLib.Error as error:
                if error.matches(GtkSource.file_saver_error_quark(),
                                 GtkSource.FileSaverError.EXTERNALLY_MODIFIED):
                    self._confirm_overwrite(target, then)
                else:
                    self._error(_("Could Not Save “{name}”").format(
                        name=target.get_basename()), error)
                return
            self.banner.set_revealed(False)
            self._watch_file()
            self._sync_title()
            if then:
                then()
            elif moved:
                self.render()  # \include now resolves from another folder

        self._saving = True
        saver.save_async(GLib.PRIORITY_DEFAULT, None, None, None, saved)

    def _confirm_overwrite(self, target: Gio.File, then) -> None:
        dialog = Adw.AlertDialog(
            heading=_("Overwrite Newer Version?"),
            body=_("“{name}” was changed by another program. "
                   "Saving will discard those changes.").format(
                       name=target.get_basename()))
        dialog.add_response("cancel", _("_Cancel"))
        dialog.add_response("overwrite", _("_Overwrite"))
        dialog.set_response_appearance("overwrite",
                                       Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", lambda _d, response: response == "overwrite"
                       and self._write(target, then, overwrite=True))
        dialog.present(self)

    def _watch_file(self) -> None:
        """Follow edits that other programs make to the open file."""
        self._disk_tag = self._read_disk_tag()
        if self._monitor:
            self._monitor.cancel()
        try:
            self._monitor = self.location.monitor_file(
                Gio.FileMonitorFlags.WATCH_MOVES, None)
        except GLib.Error:
            self._monitor = None  # e.g. a remote location without support
            return
        self._monitor.connect("changed", self._on_file_event)

    def _read_disk_tag(self) -> str | None:
        # GtkSourceFile compares whole seconds and so misses a second write that
        # closely follows the first. The entity tag includes microseconds.
        try:
            info = self.location.query_info(
                Gio.FILE_ATTRIBUTE_ETAG_VALUE, Gio.FileQueryInfoFlags.NONE, None)
        except GLib.Error:
            return None  # deleted; an editor may be about to replace it
        return info.get_etag()

    def _on_file_event(self, _monitor, _file, _other, event) -> None:
        if event not in (Gio.FileMonitorEvent.CHANGES_DONE_HINT,
                         Gio.FileMonitorEvent.RENAMED,
                         Gio.FileMonitorEvent.MOVED_IN):
            return
        if self._loading or self._saving:
            return
        if self._read_disk_tag() in (None, self._disk_tag):
            return
        if self.buffer.get_modified():
            self.banner.set_revealed(True)
        else:
            self.load(self.location)

    # --- Closing ----------------------------------------------------------

    def _on_close_request(self, *_args) -> bool:
        if not self.buffer.get_modified():
            self._dispose()
            return Gdk.EVENT_PROPAGATE
        dialog = Adw.AlertDialog(
            heading=_("Save Changes?"),
            body=_("“{name}” has unsaved changes. "
                   "Changes which are not saved will be permanently lost.").format(
                       name=self.file_name))
        dialog.add_response("cancel", _("_Cancel"))
        dialog.add_response("discard", _("_Discard"))
        dialog.add_response("save", _("_Save"))
        dialog.set_response_appearance("discard", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("save")
        dialog.connect("response", self._on_close_response)
        dialog.present(self)
        return Gdk.EVENT_STOP

    def _on_close_response(self, _dialog, response: str) -> None:
        if response == "discard":
            self._dispose()
            self.destroy()
        elif response == "save":
            self.save(then=self.close)

    def _dispose(self) -> None:
        self.completion.destroy()
        self._stop_timer()
        if self._selection_id:
            GLib.source_remove(self._selection_id)
            self._selection_id = 0
        self._set_engraving(False)
        self._engraver.cancel()
        if self._monitor:
            self._monitor.cancel()
        for handler in (self._style_handler, self._contrast_handler):
            Adw.StyleManager.get_default().disconnect(handler)
