"""How the keyboard moves between the symbols of a score. No GTK.

LilyPond does not say which staff, voice or bar a symbol is in, only where it is on
the page and in the code. The code lists each voice from start to end, so its order
is the order of the music. For steps up and down, the place on the page decides.
"""

from collections.abc import Sequence
from itertools import groupby

from .links import Link

Symbol = tuple[int, Link]  # the page, counted from 0, and the link

_SAME_ROW = 20  # points; the height of a staff


def reading_order(pages: Sequence[Sequence[Link]]) -> list[Symbol]:
    """List every symbol in the order of the code, one voice after another.

    Code that is played more than once is listed once from start to end for each
    time, and not with every note repeated on the spot.
    """
    places: dict[tuple[str, int, int], list[Symbol]] = {}
    files: dict[str, int] = {}
    for page, links in enumerate(pages):
        for link in links:
            files.setdefault(link.file, len(files))
            place = link.file, link.line, link.character
            places.setdefault(place, []).append((page, link))
    ordered = [_by_rows(places[place]) for place in
               sorted(places, key=lambda place: (files[place[0]], *place[1:]))]
    order = []
    for _, passage in groupby(ordered, key=lambda symbols: len(symbols) > 1):
        passage = list(passage)
        for time in range(max(map(len, passage))):
            order += [symbols[time] for symbols in passage if time < len(symbols)]
    return order


def _by_rows(symbols: list[Symbol]) -> list[Symbol]:
    """Sort by page, then by row from the top, then from left to right."""
    rows: list[list[Symbol]] = []
    for symbol in sorted(symbols, key=lambda symbol: (symbol[0], symbol[1].top)):
        first = rows[-1][0] if rows else None
        if (first and first[0] == symbol[0]
                and symbol[1].top - first[1].top < _SAME_ROW):
            rows[-1].append(symbol)
        else:
            rows.append([symbol])
    return [symbol for row in rows
            for symbol in sorted(row, key=lambda symbol: symbol[1].left)]


def _centre(link: Link) -> tuple[float, float]:
    return (link.left + link.right) / 2, (link.top + link.bottom) / 2


def nearest(symbols: Sequence[Symbol], to: Symbol) -> Symbol | None:
    """The symbol closest to a place, on the same page if that has any."""
    x, y = _centre(to[1])

    def distance(symbol: Symbol) -> tuple[int, float]:
        across, down = _centre(symbol[1])
        return abs(symbol[0] - to[0]), abs(across - x) + abs(down - y)

    return min(symbols, key=distance, default=None)


def next_vertically(symbols: Sequence[Symbol], start: Symbol,
                    down: bool) -> Symbol | None:
    """The closest symbol below or above, or the first one on the next page."""
    page, link = start
    x, y = _centre(link)
    sign = 1 if down else -1
    best = None
    for symbol in symbols:
        across, along = _centre(symbol[1])
        pages = (symbol[0] - page) * sign
        distance = (along - y) * sign
        if pages < 0 or (pages == 0 and distance < 1):
            continue
        # On another page, count from the edge that the step enters by.
        cost = (pages, (along * sign if pages else distance) + abs(across - x))
        if best is None or cost < best[0]:
            best = cost, symbol
    return best and best[1]
