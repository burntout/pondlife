from pondlife.links import Link
from pondlife.selection import SymbolIndex
from pondlife.snapshot import Snapshot

TEXT = 'tune = { c4 d\n  e4-. }\n{ \\tune \\tune }'
FILE = "/x/a.ly"


def link(line, character, left=0, top=0, file=FILE):
    return Link(left, top, left + 5, top + 5, file, line, character)


def index(*pages):
    snapshot = Snapshot(TEXT, FILE)
    return SymbolIndex(pages, snapshot), snapshot


def select(symbols, text, part):
    start = text.index(part)
    return symbols.symbols_in(start, start + len(part))


def test_partly_selected_code_counts_and_neighbours_do_not():
    c, d, e = link(1, 9), link(1, 12, 10), link(2, 2, 20)
    symbols, _ = index([c, d, e])
    assert select(symbols, TEXT, "4 d") == [(0, c), (0, d)]
    assert select(symbols, TEXT, "\n  ") == []
    assert select(symbols, TEXT, "4-.") == [(0, e)]
    assert symbols.symbols_in(10, 10) == []  # a cursor, not a selection


def test_code_that_is_played_twice_is_found_in_score_order():
    first, second, third = link(1, 9, 50), link(1, 9, 10, 90), link(1, 9)
    symbols, _ = index([second, first], [third])
    assert select(symbols, TEXT, "c4") == [(0, first), (0, second), (1, third)]


def test_links_to_other_places_are_ignored():
    symbols, _ = index([link(1, 9, file="/x/b.ily"), link(99, 0), link(1, 99),
                        link(0, 0)])
    assert symbols.symbols_in(0, len(TEXT)) == []


def test_edits_since_the_render_are_followed():
    c, d = link(1, 9), link(1, 12)
    symbols, snapshot = index([c, d])
    assert select(symbols, TEXT, "d") == [(0, d)]
    snapshot.record(0, 0, 3)
    text = "%\n " + TEXT
    assert select(symbols, text, "d") == [(0, d)]
    snapshot.record(text.index("c4"), 3, 0)
    text = text.replace("c4 ", "")
    assert symbols.symbols_in(0, len(text)) == [(0, d)]


def test_quoted_syllables_are_found():
    text = '{ "la la" lo }'
    syllable = link(1, text.index('la"') + 2)
    symbols = SymbolIndex([[syllable]], Snapshot(text, FILE))
    assert select(symbols, text, "la la") == [(0, syllable)]
    assert select(symbols, text, "lo") == []
