"""The main window: source editor on the left, engraved score on the right."""

from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk, GtkSource

from .engraver import Engraver, Result
from .preview import ScorePreview

RENDER_DELAY_MS = 500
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
        super().__init__(application=app, default_width=1200, default_height=800)
        self.source_file = GtkSource.File()
        self._timer = 0
        self._loading = False
        self._has_score = False
        self._engraver = Engraver(self._on_engraved)

        self._build()
        self._add_actions()
        style = Adw.StyleManager.get_default()
        self._style_handler = style.connect("notify::dark", self._sync_scheme)
        self._sync_scheme()

        self.buffer.set_text(TEMPLATE)
        self.buffer.set_modified(False)
        self.buffer.place_cursor(self.buffer.get_start_iter())
        self.buffer.connect("changed", self._on_changed)
        self.buffer.connect("modified-changed", self._sync_title)
        self.connect("close-request", self._on_close_request)
        self._sync_title()
        self.render()
        self.view.grab_focus()

    # --- Construction -----------------------------------------------------

    def _build(self) -> None:
        self.title = Adw.WindowTitle()
        header = Adw.HeaderBar(title_widget=self.title)
        header.pack_start(Gtk.Button(label="Open", action_name="win.open",
                                     tooltip_text="Open a File"))
        header.pack_start(_button("document-new-symbolic", "New Window", "app.new"))
        menu = Gio.Menu()
        section = Gio.Menu()
        section.append("Save _As…", "win.save-as")
        section.append("_Refresh Score", "win.render")
        menu.append_section(None, section)
        section = Gio.Menu()
        section.append("_About PondLife", "app.about")
        menu.append_section(None, section)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", primary=True,
                                       tooltip_text="Main Menu", menu_model=menu))
        header.pack_end(Gtk.Button(label="Save", action_name="win.save",
                                   tooltip_text="Save"))
        self.spinner = Gtk.Spinner(tooltip_text="Engraving")
        header.pack_end(self.spinner)

        paned = Gtk.Paned(position=560, shrink_start_child=False,
                          shrink_end_child=False,
                          start_child=self._build_editor(),
                          end_child=self._build_preview())
        toolbar_view = Adw.ToolbarView(content=paned)
        toolbar_view.add_top_bar(header)
        self.toasts = Adw.ToastOverlay(child=toolbar_view)
        self.set_content(self.toasts)

    def _build_editor(self) -> Gtk.Widget:
        language = GtkSource.LanguageManager.get_default().get_language("lilypond")
        self.buffer = GtkSource.Buffer(language=language)
        self.view = GtkSource.View(
            buffer=self.buffer, monospace=True, show_line_numbers=True,
            highlight_current_line=True, auto_indent=True,
            insert_spaces_instead_of_tabs=True, tab_width=2,
            smart_backspace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR,
            top_margin=6, bottom_margin=6, left_margin=6, right_margin=6,
        )
        return Gtk.ScrolledWindow(child=self.view, width_request=280)

    def _build_preview(self) -> Gtk.Widget:
        self.preview = ScorePreview()
        self.placeholder = Adw.StatusPage()
        self.stack = Gtk.Stack(width_request=280)
        self.stack.add_named(self.placeholder, "placeholder")
        self.stack.add_named(self.preview, "score")

        zoom = Gtk.Box(halign=Gtk.Align.END, valign=Gtk.Align.END,
                       margin_end=24, margin_bottom=24)
        zoom.add_css_class("linked")
        for button in (
            _button("zoom-out-symbolic", "Zoom Out", "win.zoom-out"),
            _button("zoom-fit-best-symbolic", "Fit Width", "win.zoom-fit"),
            _button("zoom-in-symbolic", "Zoom In", "win.zoom-in"),
        ):
            button.add_css_class("osd")
            zoom.append(button)
        self.stack.bind_property(
            "visible-child-name", zoom, "visible", GObject.BindingFlags.SYNC_CREATE,
            lambda _binding, name: name == "score")
        overlay = Gtk.Overlay(child=self.stack)
        overlay.add_overlay(zoom)
        return overlay

    def _add_actions(self) -> None:
        for name, handler in {
            "open": self._choose_open,
            "save": lambda: self.save(),
            "save-as": lambda: self.save_as(),
            "render": self.render,
            "zoom-in": lambda: self.preview.zoom_by(1.2),
            "zoom-out": lambda: self.preview.zoom_by(1 / 1.2),
            "zoom-fit": self.preview.zoom_fit,
        }.items():
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda *_, run=handler: run())
            self.add_action(action)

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
        dialog.add_response("close", "_Close")
        dialog.present(self)

    # --- Engraving --------------------------------------------------------

    def _on_changed(self, *_args) -> None:
        if self._loading:
            return
        self._stop_timer()
        self._timer = GLib.timeout_add(RENDER_DELAY_MS, self.render)

    def _stop_timer(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def render(self) -> bool:
        self._stop_timer()
        if not Engraver.available():
            self._show_placeholder(
                "dialog-warning-symbolic", "LilyPond Is Not Installed",
                "Install the “lilypond” package, then press F5.")
            return GLib.SOURCE_REMOVE
        folder = self.location.get_parent() if self.location else None
        self.spinner.start()
        self._engraver.start(self.text, self.file_name,
                             folder.get_path() if folder else None)
        return GLib.SOURCE_REMOVE

    def _on_engraved(self, result: Result) -> None:
        self.spinner.stop()
        # LilyPond often emits a mangled score for text that has an error, which
        # is the normal state halfway through typing. Keep the last good score
        # then, and show the partial one only when there is nothing better.
        if result.pdfs and (result.ok or not self._has_score):
            self.preview.show_pdfs(result.pdfs)
            self.stack.set_visible_child_name("score")
            self._has_score = result.ok
        elif result.ok:
            self._has_score = False
            self._show_placeholder(
                "audio-x-generic-symbolic", "No Score",
                "This file does not produce any printed music.")
        elif not self._has_score and self.stack.get_visible_child_name() != "score":
            self._show_placeholder(
                "dialog-error-symbolic", "Could Not Engrave the Score",
                "LilyPond reported an error in this file.")

    def _show_placeholder(self, icon: str, title: str, description: str) -> None:
        self.placeholder.set_icon_name(icon)
        self.placeholder.set_title(title)
        self.placeholder.set_description(description)
        self.stack.set_visible_child_name("placeholder")

    # --- Files ------------------------------------------------------------

    def _dialog(self, title: str) -> Gtk.FileDialog:
        lilypond = Gtk.FileFilter(name="LilyPond Files")
        for suffix in ("ly", "ily", "lyi"):
            lilypond.add_suffix(suffix)
        everything = Gtk.FileFilter(name="All Files")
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

        self._dialog("Open").open(self, None, chosen)

    def load(self, file: Gio.File) -> None:
        self._loading = True
        self._stop_timer()
        self._engraver.cancel()
        source = GtkSource.File(location=file)

        def loaded(loader, result):
            self._loading = False
            try:
                loader.load_finish(result)
            except GLib.Error as error:
                self.spinner.stop()
                self._error(f"Could Not Open “{file.get_basename()}”", error)
                return
            self.source_file = source
            self._has_score = False
            self.preview.get_vadjustment().set_value(0)
            self.buffer.place_cursor(self.buffer.get_start_iter())
            self.buffer.set_modified(False)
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

        dialog = self._dialog("Save As")
        dialog.set_initial_name(self.file_name)
        dialog.save(self, None, chosen)

    def _write(self, target: Gio.File, then=None) -> None:
        moved = not (self.location and self.location.equal(target))
        saver = GtkSource.FileSaver.new_with_target(
            self.buffer, self.source_file, target)

        def saved(saver, result):
            try:
                saver.save_finish(result)
            except GLib.Error as error:
                self._error(f"Could Not Save “{target.get_basename()}”", error)
                return
            self._sync_title()
            if then:
                then()
            elif moved:
                self.render()  # \include now resolves from another folder

        saver.save_async(GLib.PRIORITY_DEFAULT, None, None, None, saved)

    # --- Closing ----------------------------------------------------------

    def _on_close_request(self, *_args) -> bool:
        if not self.buffer.get_modified():
            self._dispose()
            return Gdk.EVENT_PROPAGATE
        dialog = Adw.AlertDialog(
            heading="Save Changes?",
            body=f"“{self.file_name}” has unsaved changes. "
                 "Changes which are not saved will be permanently lost.")
        dialog.add_response("cancel", "_Cancel")
        dialog.add_response("discard", "_Discard")
        dialog.add_response("save", "_Save")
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
        self._stop_timer()
        self._engraver.cancel()
        Adw.StyleManager.get_default().disconnect(self._style_handler)
