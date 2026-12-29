from pondlife.links import Link
from pondlife.reading_order import nearest, next_vertically, reading_order


def link(character, left, top, file="/a.ly"):
    return Link(left, top, left + 5, top + 5, file, 1, character)


def test_voices_follow_one_another_whatever_their_height():
    low, high, lyric = link(0, 10, 90), link(2, 20, 40), link(9, 10, 120)
    assert reading_order([[lyric, high], [low]]) == [(1, low), (0, high), (0, lyric)]


def test_music_played_twice_is_read_from_start_to_end_twice():
    # Two notes, played twice in one row and then once in the next.
    c = [link(0, 10, 50), link(0, 30, 51), link(0, 10, 150)]
    d = [link(2, 20, 48), link(2, 40, 48), link(2, 20, 148)]
    last = link(5, 60, 50)
    order = [symbol for _, symbol in reading_order([[last, *d, *c]])]
    assert order == [c[0], d[0], c[1], d[1], c[2], d[2], last]


def test_included_files_are_kept_apart():
    a, b, other = link(0, 0, 0), link(4, 20, 0), link(2, 10, 0, "/b.ily")
    assert [s for _, s in reading_order([[a, other, b]])] == [a, b, other]


def test_steps_up_and_down():
    chord, note, below = link(0, 12, 20), link(1, 10, 50), link(2, 10, 200)
    beside, overleaf = link(3, 40, 50), link(4, 10, 30)
    symbols = reading_order([[chord, note, below, beside], [overleaf]])
    assert next_vertically(symbols, (0, note), down=False) == (0, chord)
    assert next_vertically(symbols, (0, note), down=True) == (0, below)
    assert next_vertically(symbols, (0, below), down=True) == (1, overleaf)
    assert next_vertically(symbols, (1, overleaf), down=False) == (0, below)
    assert next_vertically(symbols, (0, chord), down=False) is None


def test_nearest_prefers_the_same_page():
    near, far = link(0, 10, 10), link(1, 300, 300)
    assert nearest([(1, near), (0, far)], (0, near)) == (0, far)
    assert nearest([], (0, near)) is None
