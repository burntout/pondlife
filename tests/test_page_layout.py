"""Changes to the page layout settings in LilyPond text."""

import re
import shutil
import subprocess

import gi
import pytest

gi.require_version("Poppler", "0.18")
from gi.repository import Poppler  # noqa: E402

from pondlife.page_layout import (  # noqa: E402
    LANDSCAPE, PORTRAIT, apply, changes, read)


def change(text, setting, value):
    result = apply(text, changes(text, setting, value))
    assert getattr(read(result), setting) == value
    return result


def test_orientation_is_added_after_the_first_lines():
    text = '\\version "2.24.0"  % old\n\\include "a.ly"\n\n{ c1 }\n'
    assert change(text, "orientation", LANDSCAPE) == (
        '\\version "2.24.0"  % old\n\\include "a.ly"\n\n'
        '\\paper {\n  #(set-paper-size "a4landscape")\n}\n\n{ c1 }\n')


def test_an_include_among_the_music_is_not_among_the_first_lines():
    text = '{ c1 }\n\\include "more.ly"\n'
    assert change(text, "orientation", LANDSCAPE).startswith("\\paper {")


def test_the_paper_size_is_kept():
    text = '\\paper { #(set-paper-size "letter") }\n{ c1 }'
    turned = change(text, "orientation", LANDSCAPE)
    assert '#(set-paper-size "letterlandscape")' in turned
    assert change(turned, "orientation", PORTRAIT) == text


def test_the_form_that_turns_only_the_music_is_replaced():
    text = "\\paper { #(set-paper-size \"a5\" 'landscape) }"
    assert read(text).orientation == LANDSCAPE
    assert change(text, "orientation", LANDSCAPE) == (
        '\\paper { #(set-paper-size "a5landscape") }')


def test_the_size_goes_before_the_margins_which_it_would_reset():
    text = "\\paper {  % mine\n    top-margin = 18\\mm\n}\n"
    assert change(text, "orientation", LANDSCAPE) == (
        '\\paper {  % mine\n    #(set-paper-size "a4landscape")\n'
        "    top-margin = 18\\mm\n}\n")


@pytest.mark.parametrize("block", [
    "\\paper { indent = 0 }",
    "\\paper { %{ a\n b %} indent = 0 }",
    "\\paper { #(define x\n 1)\n indent = 0 }",
])
def test_the_setting_goes_beside_code_on_the_same_line(block):
    assert change(block, "orientation", LANDSCAPE) == block.replace(
        "{", '{ #(set-paper-size "a4landscape")', 1)


def test_every_book_is_turned():
    text = ('\\book { \\paper { #(set-paper-size "a5") } { c1 } }\n'
            "\\book { { d1 } }\n\\paper { indent = 0 }\n")
    result = change(text, "orientation", LANDSCAPE)
    assert result.startswith('\\paper {\n  #(set-paper-size "a4landscape")\n}\n\n\\book')
    assert '\\book { \\paper { #(set-paper-size "a5landscape") }' in result


@pytest.mark.parametrize("text", [
    "\\paper { paper-width = 20\\cm }",
    "\\paper { #(set-paper-size '(cons (* 10 cm) (* 20 cm))) }",
])
def test_an_unusual_paper_size_is_left_alone(text):
    assert read(text).orientation is None
    assert changes(text, "orientation", LANDSCAPE) == []


@pytest.mark.parametrize("text", [
    '% \\paper { #(set-paper-size "a4landscape") }\n{ c1 }',
    '%{ \\paper { #(set-paper-size "a4landscape") } %}\n{ c1 }',
    '\\markup "\\\\paper { #(set-paper-size \\"a4landscape\\") }"',
])
def test_only_code_counts(text):
    assert read(text).orientation == PORTRAIT


@pytest.mark.parametrize("text", [
    "\\paper {", "}", '{ c1 } \\markup "a } {', "#(define x", "#(f #{ { c1 #})",
])
def test_unmatched_brackets(text):
    assert changes(text, "orientation", LANDSCAPE) == []


@pytest.mark.parametrize("text", [
    "#(define (f x) ; a ) comment {\n (string #\\{ #\\) \"}\"))",
    "f = #(define-music-function (m) (ly:music?) #{ { #m $m #'(a . b) } #})",
    "{ \\override Stem.color = #red c1 -\\tweak x ##f d }",
    "<< { c1 } \\\\ { d1 } >>",
    "#(define-public a #! { !# 1) #| ( |#",
])
def test_brackets_that_match(text):
    assert read(text) is not None


def test_the_staff_size_goes_before_the_paper_block():
    text = '\\version "2.24.0"\n\\paper { indent = 0 }\n{ c1 }\n'
    result = change(text, "staff_size", 17)
    assert result == ('\\version "2.24.0"\n\n#(set-global-staff-size 17)\n'
                      '\\paper { indent = 0 }\n{ c1 }\n')
    assert "size 17.5)" in change(result, "staff_size", 17.5)


def test_automatic_removes_the_setting():
    text = '\\version "2.24.0"\n\n{ c1 }\n'
    assert change(change(text, "staff_size", 17), "staff_size", None) == text
    assert change("#(set-global-staff-size 20) { c1 }", "staff_size", None) == "{ c1 }"


def test_lines_per_page_shares_the_paper_block():
    text = "\\paper {\n  indent = 0\n}\n{ c1 }\n"
    result = change(text, "lines_per_page", 3)
    assert result == (
        "\\paper {\n  systems-per-page = 3\n  indent = 0\n}\n{ c1 }\n")
    assert change(result, "lines_per_page", None) == text


def test_a_paper_block_for_the_lines_per_page_alone_is_removed_with_it():
    text = '\\version "2.24.0"\n\n{ c1 }\n'
    result = change(text, "lines_per_page", 3)
    assert result != text
    assert change(result, "lines_per_page", None) == text


def test_lines_per_page_as_scheme():
    text = "\\paper { max-systems-per-page = 9 systems-per-page = #4 }"
    assert read(text).lines_per_page == 4
    assert change(text, "lines_per_page", 5) == (
        "\\paper { max-systems-per-page = 9 systems-per-page = 5 }")


def test_bars_per_line_can_be_set_changed_and_removed():
    text = '\\version "2.24.0"\n\n{ c1 }\n'
    four = change(text, "bars_per_line", 4)
    three = change(four, "bars_per_line", 3)
    assert three == four.replace("(bars-per-line 4)", "(bars-per-line 3)")
    assert change(three, "bars_per_line", None) == text


def test_the_code_for_the_bars_per_line_goes_beside_the_music():
    text = "f = { c1 }\n\\header { }  % x\n\n% The book\n\\book { \\f }\n"
    result = change(text, "bars_per_line", 4)
    assert result.startswith("f = { c1 }\n\\header { }  % x\n\n% Bars per line")
    assert change(result, "bars_per_line", None) == text
    unclear = text.replace("% The book", "\\f")
    assert change(unclear, "bars_per_line", 4).startswith("% Bars per line")


def test_rearranged_code_for_the_bars_per_line_is_only_turned_off():
    text = "\\layout { \\context { \\Score \\consists #(bars-per-line 4) } }"
    assert change(text, "bars_per_line", None) == text.replace("4", "0")


MUSIC = {
    # What is engraved with three bars on a line, and the first bar of each later line.
    "plain": (r"\repeat unfold 9 { c'4 d e f }", [4, 7]),
    "break": (r"\repeat unfold 4 { c'4 d e f \break c d e f }", [4, 7]),
    "upbeat": (r"\partial 4 c'4 \repeat unfold 7 { c4 d e f }", [4, 7]),
    "meter": (r"\time 3/4 c'2. c \time 4/4 c1 c c c c", [4, 7]),
    "grace": (r"c'1 c c \grace d8 c1 c c c", [4, 7]),
    "numbers": (r"c'1 c \set Score.currentBarNumber = 20 c c c c c", [21, 24]),
    "repeat": (r"\repeat volta 2 { c'1 c c c } \alternative { { c } { d } } c c", [4, 7]),
    "page": (r"c'1 c c c \pageBreak c c c c", [4, 5, 8]),
    "tie": (r"c'1 c c2 c~ c c c1 c c c", [4, 7]),
    "held": (r"c'1 c << { c2 c c c } { c2. c2 c4 c2 } >> c1 c c c", [5, 8]),
    "short": (r"c'1 c", []),
}


@pytest.fixture(scope="module")
def engrave(tmp_path_factory):
    """Engraves each piece of music, and returns the bar number at the start of lines."""
    folder = tmp_path_factory.mktemp("scores")

    def run(name, count):
        # All of them in one run, since most of the time goes into starting LilyPond.
        # The bar numbers are the only digits left on the page.
        text = ('\\version "2.24.0"\n\\paper { print-page-number = ##f }\n'
                "\\header { tagline = ##f }\n") + "\n".join(
            f'\\book {{ \\bookOutputName "{name}{count}-{key}"\n'
            f"\\relative {{ \\omit Staff.TimeSignature {music} }} }}"
            for key, (music, _starts) in MUSIC.items())
        source = folder / "scores.ly"
        source.write_text(apply(text, changes(text, "bars_per_line", count)))
        done = subprocess.run(["lilypond", "-s", source], cwd=folder,
                              capture_output=True, text=True)
        assert (done.returncode, done.stderr) == (0, "")
        return {key: bar_numbers(folder / f"{name}{count}-{key}.pdf") for key in MUSIC}

    return run


def bar_numbers(path):
    document = Poppler.Document.new_from_file(path.as_uri())
    pages = [document.get_page(i) for i in range(document.get_n_pages())]
    # Not the 1. and 2. of repeats.
    return [int(number) for page in pages
            for number in re.findall(r"\d+(?![\d.])", page.get_text())]


@pytest.mark.skipif(shutil.which("lilypond") is None, reason="needs LilyPond")
def test_bars_per_line(engrave):
    assert engrave("on", 3) == {key: starts for key, (_music, starts) in MUSIC.items()}


@pytest.mark.skipif(shutil.which("lilypond") is None, reason="needs LilyPond")
def test_bars_per_line_turned_off(engrave):
    assert engrave("off", 0)["break"] == [2, 4, 6, 8]
