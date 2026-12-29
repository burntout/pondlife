"""Tests of the links from the score to its code."""

import shutil

import gi
import pytest

gi.require_version("Poppler", "0.18")
from gi.repository import GLib, Poppler  # noqa: E402

from pondlife.links import Link, link_at, parse_target, read_links  # noqa: E402
from tests.test_pondlife import engrave  # noqa: E402

needs_lilypond = pytest.mark.skipif(
    not shutil.which("lilypond"), reason="LilyPond is not installed"
)


def links_of(result):
    documents = [Poppler.Document.new_from_bytes(GLib.Bytes.new(pdf), None)
                 for pdf in result.pdfs]
    return [link for document in documents for n in range(document.get_n_pages())
            for link in read_links(document.get_page(n))]


def test_only_links_to_code_are_accepted():
    assert parse_target("textedit:///a%20b/%c3%a9:1.ly:3:14:15") == ("/a b/é:1.ly", 3, 14)
    for uri in ("https://lilypond.org/", "file:///a.ly:1:2:3", "textedit://a.ly:1:2:3",
                "textedit:///a.ly:1:2", "textedit:///a.ly:1:-2:3", ""):
        assert parse_target(uri) is None


def test_smallest_link_under_the_pointer_wins():
    slur = Link(0, 0, 100, 50, "/a.ly", 1, 0)
    note = Link(10, 10, 20, 20, "/a.ly", 2, 0)
    other = Link(103, 0, 110, 50, "/a.ly", 3, 0)
    links = [slur, note, other]
    assert link_at(links, 15, 15, 3) is note
    assert link_at(links, 50, 15, 3) is slur
    assert link_at(links, 102, 15, 3) is other  # nearer than the slur
    assert link_at(links, 114, 15, 3) is None


@needs_lilypond
def test_links_name_the_character_in_the_scratch_copy(tmp_path):
    (tmp_path / "in part.ily").write_text("tune = { g'4 }\n")
    text = (
        '\\version "2.24.0"\n\\include "in part.ily"\n'
        '\\header { title = \\markup \\with-url "https://example.org/" "x" }\n'
        "{ %{ é 😀 %} c'4 \\tune }\n"
    )
    (result,) = engrave((text, "my é score.ly", str(tmp_path)))
    assert result.ok, result.log
    found = {(link.file, link.line, link.character) for link in links_of(result)}
    here, there = result.source, str(tmp_path / "in part.ily")
    assert here.endswith("/my é score.ly")
    line = text.split("\n")[3]
    assert (here, 4, line.index("c'4")) in found
    assert (there, 1, 9) in found
    assert {file for file, _, _ in found} == {here, there}


@needs_lilypond
def test_link_areas_are_measured_from_the_top():
    text = '\\version "2.24.0"\n\\paper { indent = 0 }\n{ c\'1 \\break d\'1 }\n'
    (result,) = engrave((text, "a.ly", None))
    first, second = sorted(links_of(result), key=lambda link: link.character)
    assert first.top < first.bottom < second.top < second.bottom < 842 / 2
