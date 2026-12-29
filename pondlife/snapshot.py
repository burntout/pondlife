"""The text that a score was made from, and where it is after later edits. No GTK."""

from dataclasses import dataclass, field


@dataclass
class Snapshot:
    text: str = ""
    source: str = ""  # what links in the score call the text
    _edits: list[tuple[int, int, int]] = field(default_factory=list)

    @property
    def edit_count(self) -> int:
        return len(self._edits)

    def record(self, offset: int, removed: int, added: int) -> None:
        """Note that characters at `offset` were replaced, in order of editing."""
        self._edits.append((offset, removed, added))

    def current_span(self, start: int, end: int) -> tuple[int, int] | None:
        """Where a span of the text is now, or None if it has been deleted.

        Text typed inside the span becomes part of it; text typed at either edge
        does not.
        """
        for offset, removed, added in self._edits:
            if removed:
                start -= min(max(start - offset, 0), removed)
                end -= min(max(end - offset, 0), removed)
                if start == end:
                    return None
            if offset <= start:
                start += added
                end += added
            elif offset < end:
                end += added
        return start, end
