"""The main window: a LilyPond source editor."""

from gi.repository import Adw, Gdk, Gio, GLib, Gtk, GtkSource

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
        super().__init__(application=app, default_width=800, default_height=800)
        self.source_file = GtkSource.File()
        self._loading = False

        self._build()
        self._add_actions()
        style = Adw.StyleManager.get_default()
        self._style_handler = style.connect("notify::dark", self._sync_scheme)
        self._sync_scheme()

        self.buffer.set_text(TEMPLATE)
        self.buffer.set_modified(False)
        self.buffer.place_cursor(self.buffer.get_start_iter())
        self.buffer.connect("modified-changed", self._sync_title)
        self.connect("close-request", self._on_close_request)
        self._sync_title()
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
        menu.append_section(None, section)
        section = Gio.Menu()
        section.append("_About PondLife", "app.about")
        menu.append_section(None, section)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", primary=True,
                                       tooltip_text="Main Menu", menu_model=menu))
        header.pack_end(Gtk.Button(label="Save", action_name="win.save",
                                   tooltip_text="Save"))

        toolbar_view = Adw.ToolbarView(content=self._build_editor())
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

    def _add_actions(self) -> None:
        for name, handler in {
            "open": self._choose_open,
            "save": lambda: self.save(),
            "save-as": lambda: self.save_as(),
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
        source = GtkSource.File(location=file)

        def loaded(loader, result):
            self._loading = False
            try:
                loader.load_finish(result)
            except GLib.Error as error:
                self._error(f"Could Not Open “{file.get_basename()}”", error)
                return
            self.source_file = source
            self.buffer.place_cursor(self.buffer.get_start_iter())
            self.buffer.set_modified(False)
            self._sync_title()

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
        Adw.StyleManager.get_default().disconnect(self._style_handler)
