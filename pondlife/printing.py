"""Prints engraved scores through the GTK print dialog."""

from gi.repository import Gtk

DEFAULT_PAPER = "iso_a4"


class ScorePrint(Gtk.PrintOperation):
    """A print job for Poppler pages, on A4 unless the user picks another size."""

    def __init__(self, pages: list, name: str):
        # GTK would otherwise take the paper size from the locale, which is
        # US Letter in some of them.
        setup = Gtk.PageSetup()
        setup.set_paper_size_and_default_margins(Gtk.PaperSize.new(DEFAULT_PAPER))
        super().__init__(
            n_pages=len(pages),
            job_name=name,
            default_page_setup=setup,
            embed_page_setup=True,  # offer the paper size in the dialog
            # LilyPond has put margins in the page already. Measuring from the
            # edge of the paper keeps them from being added twice.
            use_full_page=True,
            unit=Gtk.Unit.POINTS,
            allow_async=True,
        )
        self._pages = pages
        self.connect("request-page-setup", self._turn_paper)
        self.connect("draw-page", self._draw)

    def _turn_paper(self, _operation, _context, number, setup) -> None:
        width, height = self._pages[number].get_size()
        setup.set_orientation(Gtk.PageOrientation.LANDSCAPE if width > height
                              else Gtk.PageOrientation.PORTRAIT)

    def _draw(self, _operation, context, number) -> None:
        page = self._pages[number]
        width, height = page.get_size()
        paper_width, paper_height = context.get_width(), context.get_height()
        # Print at the engraved size, but shrink a page that is too large. The
        # tolerance is for PDF sizes, which are rounded: A4 must stay unscaled.
        scale = min(paper_width / width, paper_height / height)
        if scale > 0.995:
            scale = 1.0
        cairo = context.get_cairo_context()
        cairo.translate((paper_width - width * scale) / 2,
                        (paper_height - height * scale) / 2)
        cairo.scale(scale, scale)
        page.render_for_printing(cairo)
