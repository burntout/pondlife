import random

import pytest

from pondlife.snapshot import Snapshot

TEXT = "ab c4-. de"  # the span under test is "c4-."


@pytest.mark.parametrize("edits, expected", [
    ([], "c4-."),
    ([(0, 0, "xyz")], "c4-."),
    ([(3, 0, "x")], "c4-."),  # typed just before
    ([(7, 0, "x")], "c4-."),  # typed just after
    ([(5, 0, "x")], "c4x-."),
    ([(0, 3, "")], "c4-."),
    ([(8, 2, "")], "c4-."),
    ([(1, 3, "")], "4-."),
    ([(5, 4, "")], "c4"),
    ([(4, 1, ""), (4, 0, "16")], "c16-."),
    ([(0, 0, "xyz"), (1, 4, ""), (0, 1, "")], "c4-."),
    ([(3, 4, "")], None),
    ([(0, 10, ""), (0, 0, TEXT)], None),  # undone, but no longer known to be the same
])
def test_span_follows_edits(edits, expected):
    snapshot, text = Snapshot(TEXT), TEXT
    for offset, removed, added in edits:
        snapshot.record(offset, removed, len(added))
        text = text[:offset] + added + text[offset + removed:]
    span = snapshot.current_span(3, 7)
    assert (span and text[slice(*span)]) == expected


def test_surviving_characters_stay_inside():
    """Compare with a list whose items carry their own identity."""
    rng = random.Random(1)
    for _ in range(2000):
        items = list(range(12))
        start, end = sorted(rng.sample(range(13), 2))
        snapshot = Snapshot("x" * 12)
        for _ in range(4):
            offset = rng.randint(0, len(items))
            removed = rng.randint(0, min(3, len(items) - offset))
            added = rng.randint(0, 2)
            items[offset:offset + removed] = [None] * added
            snapshot.record(offset, removed, added)
        span = snapshot.current_span(start, end)
        kept = [i for i in items if i is not None and start <= i < end]
        if span:
            inside = items[slice(*span)]
            assert [i for i in inside if i is not None] == kept
        else:
            assert not kept
