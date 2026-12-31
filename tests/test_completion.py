import json
import re
from pathlib import Path

import pytest

from pondlife.completion import complete, find_place

EXAMPLE = Path(__file__).parent.parent / "examples" / "cant-help-lovin-dat-man.ly"


def names(text: str) -> list[str]:
    """Complete at the | in the text."""
    before, after = text.split("|")
    return complete(before + after, len(before)).names


@pytest.mark.parametrize("text, block", [
    ("", "file"),
    ("\\book {", "book"),
    ("\\book { \\bookpart {", "bookpart"),
    ("\\score {", "score"),
    ("\\score { { c }", "score"),
    ("\\score { << { c } >>", "score"),
    ("\\header {", "header"),
    ("\\header { title = \\markup {", "markup"),
    ("\\header { title = \\markup \\bold", "markup"),
    ("\\header { title = \\markup \\bold \"x\"", "header"),
    ("\\header { title = \\markup \\bold { x }", "header"),
    ("\\paper {", "paper"),
    ("\\layout {", "layout"),
    ("\\layout { \\context {", "context"),
    ("\\layout { \\context { \\Staff }", "layout"),
    ("\\midi {", "midi"),
    ("{", "music"),
    ("{ \\context Voice {", "music"),
    ("\\relative c' {", "music"),
    ("\\relative c' { c4 <c e g>->", "music"),
    ("\\new Staff \\with {", "with"),
    ("\\new Staff \\with { } {", "music"),
    ("\\new Staff \\with { } <<", "music"),
    ("\\score { << \\new Lyrics \\lyricsto \"a\" {", "lyrics"),
    ("\\score { << \\new Lyrics \\lyricsto \"a\" \\words \\new Staff {", "music"),
    ("{ c } \\addlyrics {", "lyrics"),
    ("\\chords { \\repeat unfold 2 {", "chords"),
    ("\\chordmode { c } \\relative {", "music"),
    ("\\drums { \\repeat unfold 2 { bd } <<", "drums"),
    ("\\figures {", "figures"),
    ("{ c4^\\markup {", "markup"),
    ("{ c4^\\markup { \\bold { a", "markup"),
    ("{ c4^\\markup { a } d", "music"),
    ("\\markup { \\score {", "score"),
    ("{ c % }\n", "music"),
    ("{ c %{ } %} d", "music"),
    ("{ \\mark \"}\" d", "music"),
    ("{ \\override Stem.color = #red ", "music"),
    ("{ \\foo #'(a . \"}\") d", "music"),
    ("f = #(define-music-function (x) (ly:music?) #{ \\relative {", "music"),
    ("f = #(define-music-function (x) (ly:music?) #{ { $x } #})\n", "file"),
    ("{ c } }", "file"),  # one bracket too many
    ("{ << c }", "file"),  # one too few
])
def test_block(text, block):
    assert find_place(text).block == block


@pytest.mark.parametrize("text", [
    "% \\rel|", "{ c % \\rel|", "%{ \\rel|", "\"\\rel|", "\\markup \"a \\rel|",
    "#(define \\rel|", "{ #'\\rel|", "f = #(define-music-function () () \\rel|",
    "{ \\\\rel|", "{ \\\\|", "\\re|lative", "{ c4 d|", "{ c4. fis|",
    "\\header { title = my|", "\\header { a.t| }",
])
def test_nothing_to_complete(text):
    assert names(text) == []


def test_commands_depend_on_the_block():
    assert "\\relative" in names("\\rel|")
    assert names("\\header { \\rel| }") == []
    assert names("\\paper { \\rel| }") == []
    assert names("\\markup { \\rel| }") == []
    assert names("\\markup { \\ital| }") == ["\\italic"]
    assert names("{ \\ital| }") == ["\\italianChords"]
    assert names("{ \\head| }") == []
    assert names("\\score { \\head| }") == ["\\header"]
    assert names("\\consi|") == names("{ \\consi| }") == []
    assert names("\\new Staff \\with { \\consi| }") == ["\\consists"]
    assert names("\\layout { \\consi| }") == []
    assert names("\\layout { \\context { \\consi| } }") == ["\\consists"]
    assert names("{ \\key c \\maj| }") == ["\\major"]
    assert names("\\score { { c } \\layout { } \\mid| }") == ["\\midi"]


def test_names_without_a_backslash():
    assert names("\\header { ti| }") == ["title"]
    assert names("\\header {\n  title = \"a\"\n  comp| }") == ["composer"]
    assert names("\\header { title = \"a\" comp| }") == ["composer"]
    assert names("\\paper {\n  indent = 1\\cm\n  system-c| }") == ["system-count"]
    assert names("\\layout { rag| }") == ["ragged-last", "ragged-right"]
    assert "instrumentName" in names("\\new Staff \\with { instr| }")
    assert names("\\new Pia| ") == ["PianoStaff"]
    assert names("{ \\set Staff.instrumentN| }") == ["instrumentName"]
    assert "Staff" in names("{ \\set Sta| }")
    assert "title" in names("\\header { | }")
    assert "title" not in names("\\header { title = | }")


def test_the_start_of_a_line_continues_no_word():
    text = "{ c4 \\bre\n"
    found = complete(text, len(text))
    assert found.start == len(text) and "\\relative" in found.names


def test_case_is_ignored_but_decides_the_order():
    assert names("\\new piano| ") == ["PianoStaff"]
    found = names("\\layout { \\context { \\S| } }")
    assert found[0] == "\\Score" and "\\stemUp" in found


def test_variables_can_be_used_where_their_values_can():
    text = ("tuneA = \\relative c' { c }\ntuneB = { d }\ntuneC = \\tuneA\n"
            "tuneD = \\markup { a }\ntuneE = \\layout { }\ntuneF = #3\n"
            "tuneG =\n#(define-music-function () () #{ c #})\n")
    music = ["\\tuneA", "\\tuneB", "\\tuneC", "\\tuneG"]
    assert names(text + "{ \\tune| }") == sorted([*music, "\\tuneD"])
    assert names(text + "\\score { \\tune| }")[:3] == music[:3]
    assert names(text + "\\markup { \\tune| }") == ["\\tuneD"]
    assert names(text + "\\layout { \\tune| }") == ["\\tuneD", "\\tuneE"]
    assert names("\\tune|\n" + text) == []  # not yet defined there
    assert names("\\header { tuneA = \\markup { a } }\n\\tune|") == []


def test_the_example_uses_only_known_keywords():
    """Each command in a real score must be offered at the place where it stands."""
    text = EXAMPLE.read_text()
    checked = 0
    for command in re.finditer(r"\\[A-Za-z]+", text):
        if find_place(text[:command.start()]) is None:
            continue
        assert command[0] in complete(
            text[:command.end()], command.end()).names, command
        checked += 1
    assert checked > 30


def test_keywords_are_sorted_and_unique():
    path = Path(__file__).parent.parent / "pondlife" / "data" / "keywords.json"
    for found in json.loads(path.read_text())["commands"].values():
        assert found == sorted(set(found)) and found
