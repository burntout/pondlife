"""Which symbols in the score come from a selected part of the text. No GTK."""

from collections.abc import Iterable

from .links import Link
from .snapshot import Snapshot
from .spans import symbol_spans


class SymbolIndex:
    """The links of one score, arranged for looking them up by their code.

    Several symbols can share a piece of code: a variable that is played twice
    is written once and engraved twice.
    """

    def __init__(self, pages: Iterable[Iterable[Link]], snapshot: Snapshot):
        self._snapshot = snapshot
        self._symbols: dict[tuple[int, int], list[tuple[int, Link]]] = {}
        for page, links in enumerate(pages):
            for link in links:
                if link.file == snapshot.source:
                    place = link.line, link.character
                    self._symbols.setdefault(place, []).append((page, link))
        self._original: dict[tuple[int, int], tuple[int, int]] | None = None
        self._current: list[tuple[int, int, tuple[int, int]]] = []
        self._edits = -1  # how many edits the current spans allow for

    def _update(self) -> None:
        # Worked out when first needed, and then again only after an edit, since
        # a selection changes many times while it is dragged.
        if self._original is None:
            self._original = symbol_spans(self._snapshot.text, self._symbols)
        if self._edits == self._snapshot.edit_count:
            return
        self._edits = self._snapshot.edit_count
        self._current = []
        for place, span in self._original.items():
            now = self._snapshot.current_span(*span)
            if now:
                self._current.append((*now, place))

    def symbols_in(self, start: int, end: int) -> list[tuple[int, Link]]:
        """The page and link of each symbol whose code is at least partly selected.

        Offsets are in the current text. The order is that of the score.
        """
        if start == end:
            return []
        self._update()
        found = [symbol for first, last, place in self._current
                 if first < end and last > start
                 for symbol in self._symbols[place]]
        return sorted(found, key=lambda item: (item[0], item[1].top, item[1].left))
