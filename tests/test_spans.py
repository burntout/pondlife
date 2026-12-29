import pytest

from pondlife.spans import offset_of, symbol_span


@pytest.mark.parametrize("text", [
    # The span starts at « and should end at ».
    "{ «c'4-.»\\p d }",
    "{ «cis''!4.->-1»( d) }",
    "{ c'4«-.»-> }",
    "{ c4«-1»-> }",
    "{ c4->«\\p» }",
    "{ «c4»-\"text\" }",
    "{ c4«-\"some text\"» d }",
    "{ «c4»^\\markup { a } }",
    "{ c4«^\\markup \\bold { a \"}\" { b } }» d }",
    "{ c4«^\\fermata» d }",
    "{ c4«--» d }",
    "{ <«c'» e>8 }",
    "{ <c «e»>8 }",
    "{ «c4»~ c }",
    "{ «c8»[ d] }",
    "{ c8«[» d] }",
    "{ c4«\\<» d\\! }",
    "{ «r4»}",
    "{ «c1:m7/e» }",
    "{ c4«:16» }",
    "{ «\\key d \\major» c }",
    "{ «\\time 3/4» c }",
    "{ «\\clef \"bass_8\"» c }",
    "{ «\\tempo \"Fast one\" 4 = 120» c }",
    "{ «\\tuplet 3/2» { c d e } }",
    "{ la «--» la }",
    "{ la «__» la }",
    "{ «don't,» la }",
    "{ «lä» la }",
    "{ «c4»% comment\n }",
    "{ «c4»",
    "{ c4«^»",
])
def test_span(text):
    start = text.index("«")
    end = text.index("»") - 1
    plain = text.replace("«", "").replace("»", "")
    assert plain[slice(*symbol_span(plain, start))] == plain[start:end]


def test_link_to_closing_quote_covers_the_string():
    text = '% it"s\n{ "two \\" words" la "" }'
    start = text.index('"two')
    end = text.index('words"') + 6
    assert symbol_span(text, end - 1) == (start, end)
    assert symbol_span(text, start) == (start, end)


def test_offset_counts_lines_as_lilypond_does():
    text = "a\u2028b\rc\né😀d"
    assert offset_of(text, 2, 2) == text.index("d")
    for line, character in ((0, 0), (3, 0), (2, 3), (1, 99)):
        assert offset_of(text, line, character) is None
