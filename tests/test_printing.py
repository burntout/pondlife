"""Printing tests. They export to a PDF, so they need no printer."""

import cairo
import gi
import pytest

gi.require_version("Gtk", "4.0")
gi.require_version("Poppler", "0.18")
from gi.repository import GLib, Gtk, Poppler  # noqa: E402

from pondlife.printing import ScorePrint  # noqa: E402

A4 = (595, 842)
MARK = 100  # side of the black square in the middle of each test page

pytestmark = pytest.mark.skipif(not Gtk.init_check(), reason="No display")


def make_pages(path, *sizes):
    surface = cairo.PDFSurface(str(path), *sizes[0])
    context = cairo.Context(surface)
    for width, height in sizes:
        surface.set_size(width, height)
        context.rectangle((width - MARK) / 2, (height - MARK) / 2, MARK, MARK)
        context.fill()
        context.show_page()
    surface.finish()
    return read_pages(path)


def read_pages(path):
    document = Poppler.Document.new_from_bytes(GLib.Bytes.new(path.read_bytes()), None)
    return [document.get_page(n) for n in range(document.get_n_pages())]


def export(tmp_path, *sizes, paper=None):
    operation = ScorePrint(make_pages(tmp_path / "in.pdf", *sizes), "a.ly")
    if paper:
        operation.get_default_page_setup().set_paper_size(Gtk.PaperSize.new(paper))
    operation.set_allow_async(False)
    operation.set_export_filename(str(tmp_path / "out.pdf"))
    operation.run(Gtk.PrintOperationAction.EXPORT, None)
    return read_pages(tmp_path / "out.pdf")


def mark_box(page):
    """Bounds of the black pixels, at one pixel per point."""
    width, height = map(round, page.get_size())
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
    context = cairo.Context(surface)
    context.set_source_rgb(1, 1, 1)
    context.paint()
    page.render(context)
    surface.flush()
    data, stride = surface.get_data(), surface.get_stride()
    dark = [(x, y) for y in range(height) for x in range(width)
            if data[y * stride + x * 4] < 128]
    xs, ys = zip(*dark)
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def test_default_is_a4_at_engraved_size(tmp_path):
    (page,) = export(tmp_path, (595.28, 841.89))
    assert page.get_size() == pytest.approx(A4, abs=1)
    left, top, right, bottom = mark_box(page)
    assert (right - left, bottom - top) == pytest.approx((MARK, MARK), abs=1)
    assert (left + right, top + bottom) == pytest.approx(A4, abs=3)


def test_paper_turns_for_each_page(tmp_path):
    portrait, landscape = export(tmp_path, A4, A4[::-1])
    for page, size in ((portrait, A4), (landscape, A4[::-1])):
        left, top, right, bottom = mark_box(page)
        shown = page.get_size()
        assert sorted(shown) == pytest.approx(sorted(size), abs=1)
        assert (right - left, bottom - top) == pytest.approx((MARK, MARK), abs=1)
        assert (left + right, top + bottom) == pytest.approx(shown, abs=3)


def test_large_page_shrinks_and_small_page_does_not_grow(tmp_path):
    large, small = export(tmp_path, (1190, 1684), (420, 595))
    for page, side in ((large, MARK / 2), (small, MARK)):
        assert page.get_size() == pytest.approx(A4, abs=1)
        left, _top, right, _bottom = mark_box(page)
        assert right - left == pytest.approx(side, abs=1)


def test_other_paper_can_be_chosen(tmp_path):
    (page,) = export(tmp_path, A4, paper="na_letter")
    assert page.get_size() == pytest.approx((612, 792), abs=1)
