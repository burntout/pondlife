"""A scrolling, zoomable view of engraved PDF pages."""

import cairo
from gi.repository import Adw, Gdk, GLib, GObject, Graphene, Gtk, Poppler

from .accessible import set_accessible_name
from .i18n import _
from .links import Link, link_at, read_links
from .reading_order import Symbol, nearest, next_vertically, reading_order

MARGIN = 18
SPACING = 18
CLICK_TOLERANCE = 4  # pixels
HIGHLIGHT = 0.976, 0.941, 0.42  # the yellow that marks code in the editor
OUTLINE = 0.45, 0.25, 0.0  # dark enough to stand out from the paper
CURSOR = 0.11, 0.44, 0.85
HIGHLIGHT_PADDING = 3  # points, so that single notes stand out too
MIN_ZOOM, MAX_ZOOM = 0.25, 5.0


class _Page(Gtk.DrawingArea):
    """One sheet of paper, rasterised lazily and cached until size changes."""

    def __init__(self):
        super().__init__(halign=Gtk.Align.CENTER,
                         accessible_role=Gtk.AccessibleRole.IMG)
        self.add_css_class("card")
        self.add_css_class("score-page")
        self.page = None
        self.zoom = 1.0
        self.highlights: list[Link] = []
        self.current: Link | None = None  # the symbol that the keyboard is on
        self._surface = None
        self.set_draw_func(self._draw)

    def configure(self, page, zoom: float) -> None:
        if page is self.page and zoom == self.zoom:
            return
        self.page, self.zoom, self._surface = page, zoom, None
        width, height = page.get_size()
        self.set_content_width(round(width * zoom))
        self.set_content_height(round(height * zoom))
        self.queue_draw()

    def highlight(self, links: list[Link]) -> None:
        if links != self.highlights:
            self.highlights = links
            self.queue_draw()

    def mark_current(self, link: Link | None) -> None:
        if link != self.current:
            self.current = link
            self.queue_draw()

    def realise_raster(self) -> None:
        factor = self.get_scale_factor()
        if self._surface and self._surface.get_device_scale()[0] == factor:
            return
        surface = cairo.ImageSurface(
            cairo.FORMAT_RGB24,
            self.get_content_width() * factor,
            self.get_content_height() * factor,
        )
        surface.set_device_scale(factor, factor)
        context = cairo.Context(surface)
        context.set_source_rgb(1, 1, 1)
        context.paint()
        context.scale(self.zoom, self.zoom)
        self.page.render(context)
        self._surface = surface
        self.queue_draw()

    def drop_raster(self) -> None:
        if self._surface:
            self._surface = None
            self.queue_draw()

    def _draw(self, _area, context, _width, _height) -> None:
        if self._surface:
            context.set_source_surface(self._surface, 0, 0)
        else:
            context.set_source_rgb(1, 1, 1)
        context.paint()
        if self.highlights:
            context.save()
            self._draw_highlights(context)
            context.restore()
        if self.current:
            self._draw_current(context, self.current)

    def _draw_current(self, context, link: Link) -> None:
        # Outside of a highlight's outline, so that both can be seen.
        left, top, right, bottom = (
            edge * self.zoom + side * (HIGHLIGHT_PADDING * self.zoom + 4)
            for edge, side in ((link.left, -1), (link.top, -1),
                               (link.right, 1), (link.bottom, 1)))
        context.rectangle(left, top, right - left, bottom - top)
        context.set_source_rgb(*CURSOR)
        context.set_line_width(3)
        context.stroke()

    def _draw_highlights(self, context) -> None:
        """Mark areas with a colour and an outline, since not everyone sees both."""
        context.save()
        context.scale(self.zoom, self.zoom)
        for link in self.highlights:
            context.rectangle(
                link.left - HIGHLIGHT_PADDING, link.top - HIGHLIGHT_PADDING,
                link.right - link.left + 2 * HIGHLIGHT_PADDING,
                link.bottom - link.top + 2 * HIGHLIGHT_PADDING)
        context.restore()
        contrast = Adw.StyleManager.get_default().get_high_contrast()
        context.set_source_rgb(*((0, 0, 0) if contrast else OUTLINE))
        context.set_line_width(6 if contrast else 3)  # half of it stays visible
        context.stroke_preserve()
        # Clean the inside, so that only the outer edge of overlapping areas is left.
        context.clip()
        if self._surface:
            context.set_source_surface(self._surface, 0, 0)
        else:
            context.set_source_rgb(1, 1, 1)
        context.paint()
        # Multiplying tints the paper and leaves the ink black.
        context.set_operator(cairo.OPERATOR_MULTIPLY)
        context.set_source_rgb(*HIGHLIGHT)
        context.paint()


class ScorePreview(Gtk.ScrolledWindow):
    @GObject.Signal(arg_types=(object,))
    def clicked(self, link: Link | None) -> None:
        """The score was clicked, on the symbol with this link or on none."""

    @GObject.Signal(arg_types=(object,))
    def moved(self, link: Link) -> None:
        """The keyboard went to the symbol with this link."""

    @GObject.Signal(arg_types=(object,))
    def chosen(self, link: Link) -> None:
        """Enter was pressed on the symbol with this link."""

    def __init__(self):
        super().__init__(hexpand=True, vexpand=True,
                         accessible_role=Gtk.AccessibleRole.GROUP)
        set_accessible_name(self, _("Score"))
        self._documents = []  # keeps the PDF data behind the pages alive
        self._pages = []
        self._links: list[list[Link]] = []  # for each page
        self._widgets: list[_Page] = []
        self._order: list[Symbol] = []  # for the keyboard
        self._current: Symbol | None = None
        self._zoom: float | None = None  # None means fit to width
        self._pinch_zoom = 1.0  # when the current pinch began
        self._update_id = 0
        self._box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=SPACING,
            margin_top=MARGIN,
            margin_bottom=MARGIN,
            margin_start=MARGIN,
            margin_end=MARGIN,
            valign=Gtk.Align.START,
        )
        self.set_child(self._box)
        self.get_hadjustment().connect("notify::page-size", self._queue_update)
        self.get_vadjustment().connect("notify::page-size", self._queue_update)
        self.get_vadjustment().connect("value-changed", self._queue_update)
        self.connect("notify::scale-factor", self._queue_update)

        scroll = Gtk.EventControllerScroll(
            flags=Gtk.EventControllerScrollFlags.VERTICAL,
            propagation_phase=Gtk.PropagationPhase.CAPTURE,
        )
        scroll.connect("scroll", self._on_scroll)
        self.add_controller(scroll)
        pinch = Gtk.GestureZoom(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        pinch.connect("begin", self._on_pinch_begin)
        pinch.connect("scale-changed", self._on_pinch)
        self.add_controller(pinch)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)
        focus = Gtk.EventControllerFocus()
        focus.connect("enter", lambda *_: self._show_current(True))
        focus.connect("leave", lambda *_: self._show_current(False))
        self.add_controller(focus)

    @property
    def page_count(self) -> int:
        return len(self._pages)

    @property
    def pages(self) -> list:
        """The Poppler pages on show, in a list that later scores do not change."""
        return list(self._pages)

    @property
    def links(self) -> list[list[Link]]:
        """The links from symbols to code, for each page."""
        return self._links

    @property
    def zoom(self) -> float:
        return self._zoom or self._fit_zoom()

    def show_pdfs(self, pdfs: list[bytes]) -> None:
        """Replace the pages in place, which preserves the scroll position."""
        self._documents = [
            Poppler.Document.new_from_bytes(GLib.Bytes.new(data), None)
            for data in pdfs
        ]
        self._pages = [
            document.get_page(index)
            for document in self._documents
            for index in range(document.get_n_pages())
        ]
        self._links = [read_links(page) for page in self._pages]
        self._order = reading_order(self._links)
        if self._current:  # stay near the same place
            self._current = nearest(self._order, self._current)
        while len(self._widgets) < len(self._pages):
            widget = _Page()
            self._add_pointer(widget)
            self._widgets.append(widget)
            self._box.append(widget)
        while len(self._widgets) > len(self._pages):
            self._box.remove(self._widgets.pop())
        for number, widget in enumerate(self._widgets, 1):
            set_accessible_name(widget, _("Page {number} of {total}").format(
                number=number, total=len(self._widgets)))
        self._show_current(self.has_focus())
        self._update()

    def highlight(self, symbols: list[Symbol]) -> None:
        """Mark these symbols, each a page index and a link, and no others."""
        for index, widget in enumerate(self._widgets):
            widget.highlight([link for page, link in symbols if page == index])

    def redraw(self) -> None:
        """Draw the highlights again, after a change to how they look."""
        for widget in self._widgets:
            widget.queue_draw()

    def reveal(self, symbols: list[Symbol]) -> None:
        """Scroll to the first of these symbols, unless one is in view already."""
        areas = [self._area(page, link) for page, link in symbols]
        across, down = self.get_hadjustment(), self.get_vadjustment()
        if not areas or any(
            left < across.get_value() + across.get_page_size()
            and right > across.get_value()
            and top < down.get_value() + down.get_page_size()
            and bottom > down.get_value()
            for left, top, right, bottom in areas
        ):
            return
        left, top, right, bottom = areas[0]
        across.clamp_page(left - MARGIN, right + MARGIN)
        # A third of the way down, which leaves the music that follows in view.
        down.set_value(top - down.get_page_size() / 3)

    def _area(self, page: int, link: Link) -> tuple[float, float, float, float]:
        """The edges of a symbol, in the coordinates of the scrolled content."""
        widget = self._widgets[page]
        _found, corner = widget.compute_point(self._box, Graphene.Point())
        x, y, zoom = corner.x + MARGIN, corner.y + MARGIN, widget.zoom
        return (x + link.left * zoom, y + link.top * zoom,
                x + link.right * zoom, y + link.bottom * zoom)

    def zoom_by(self, factor: float) -> None:
        self._set_zoom(self.zoom * factor)

    def _set_zoom(self, zoom: float) -> None:
        self._zoom = min(MAX_ZOOM, max(MIN_ZOOM, zoom))
        self._update()

    def _on_pinch_begin(self, _gesture, _sequence) -> None:
        self._pinch_zoom = self.zoom

    def _on_pinch(self, gesture, scale: float) -> None:
        found, x, y = gesture.get_bounding_box_center()
        if found:
            self._zoom_around(self._pinch_zoom * scale, x, y)

    def _zoom_around(self, zoom: float, x: float, y: float) -> None:
        """Change the zoom, but keep the music at this point of the view in place."""
        before = self.zoom
        self._set_zoom(zoom)
        for adjustment, point in ((self.get_hadjustment(), x),
                                  (self.get_vadjustment(), y)):
            place = adjustment.get_value() + point - MARGIN
            value = place * self.zoom / before + MARGIN - point
            # The new size is not known until the next layout, which also corrects
            # this one. The old size could cut the new position short.
            adjustment.set_upper(max(adjustment.get_upper(),
                                     value + adjustment.get_page_size()))
            adjustment.set_value(value)

    def zoom_fit(self) -> None:
        self._zoom = None
        self._update()

    def _fit_zoom(self) -> float:
        if not self._pages:
            return 1.0
        widest = max(page.get_size()[0] for page in self._pages)
        available = self.get_hadjustment().get_page_size() - 2 * MARGIN
        return min(MAX_ZOOM, max(MIN_ZOOM, available / widest))

    def _add_pointer(self, widget: _Page) -> None:
        # Acts on release, so that dragging to scroll a touch screen is no click.
        click = Gtk.GestureClick(button=Gdk.BUTTON_PRIMARY)
        click.connect("released", lambda gesture, _presses, x, y: self.emit(
            "clicked", self._link_at(gesture.get_widget(), x, y)))
        widget.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._on_motion)
        widget.add_controller(motion)

    def _link_at(self, widget: _Page, x: float, y: float) -> Link | None:
        links = self._links[self._widgets.index(widget)]
        zoom = widget.zoom
        return link_at(links, x / zoom, y / zoom, CLICK_TOLERANCE / zoom)

    def _on_motion(self, controller, x: float, y: float) -> None:
        widget = controller.get_widget()
        widget.set_cursor_from_name("pointer" if self._link_at(widget, x, y) else None)

    def _on_key(self, _controller, key, _code, state) -> bool:
        if state & Gtk.accelerator_get_default_mod_mask() or not self._order:
            return False
        if key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            if self._current:
                self.emit("chosen", self._current[1])
            return True
        target = self._target(key)
        if target is None:
            return False
        if target == self._current:
            self.error_bell()  # there is nothing further that way
            return True
        self._current = target
        self._show_current(True)
        self.reveal([target])
        self.emit("moved", target[1])
        return True

    def _target(self, key: int) -> Symbol | None:
        """Where a key leads from the current symbol, or None for other keys."""
        order, current = self._order, self._current
        if key in (Gdk.KEY_Home, Gdk.KEY_End):
            return order[0 if key == Gdk.KEY_Home else -1]
        if key not in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down):
            return None
        if current is None:
            return order[0]
        if key in (Gdk.KEY_Up, Gdk.KEY_Down):
            return next_vertically(order, current, key == Gdk.KEY_Down) or current
        index = order.index(current) + (1 if key == Gdk.KEY_Right else -1)
        return order[min(max(index, 0), len(order) - 1)]

    def _show_current(self, visible: bool) -> None:
        for index, widget in enumerate(self._widgets):
            here = visible and self._current and self._current[0] == index
            widget.mark_current(self._current[1] if here else None)

    def _on_scroll(self, controller, _dx, dy) -> bool:
        if not controller.get_current_event_state() & Gdk.ModifierType.CONTROL_MASK:
            return False
        self.zoom_by(1.1**-dy)
        return True

    def _queue_update(self, *_args) -> None:
        # Resizing inside a layout pass is not allowed, so wait for idle.
        if not self._update_id:
            self._update_id = GLib.idle_add(self._update)

    def _update(self) -> bool:
        if self._update_id:
            GLib.source_remove(self._update_id)
            self._update_id = 0
        zoom = self.zoom
        adjustment = self.get_vadjustment()
        extent = max(adjustment.get_page_size(), 1)
        # Rasterise one viewport beyond each edge, and free everything else.
        top = adjustment.get_value() - extent
        bottom = adjustment.get_value() + 2 * extent
        y = MARGIN
        for widget, page in zip(self._widgets, self._pages, strict=True):
            widget.configure(page, zoom)
            height = widget.get_content_height()
            if y + height >= top and y <= bottom:
                widget.realise_raster()
            else:
                widget.drop_raster()
            y += height + SPACING
        return GLib.SOURCE_REMOVE
