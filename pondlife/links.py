"""The links from symbols in an engraved score to the code behind them. No GTK.

LilyPond's "point and click" puts a link over most symbols, for example
textedit:///folder/file.ly:LINE:CHARACTER:COLUMN. A score can also contain links
of its own making, so they are data for finding a place in the text and nothing
more: never open one, or the file that it names.
"""

import os
import re
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import unquote_to_bytes

_TEXTEDIT = re.compile(
    r"textedit://(?P<file>/.*):(?P<line>[0-9]{1,9}):(?P<char>[0-9]{1,9}):[0-9]+",
    re.DOTALL,
)


@dataclass(frozen=True)
class Link:
    # The area on the page, in points from its top left corner.
    left: float
    top: float
    right: float
    bottom: float
    file: str
    line: int  # 1-based
    character: int  # 0-based, counting characters and not bytes

    @property
    def size(self) -> float:
        return (self.right - self.left) * (self.bottom - self.top)

    def distance(self, x: float, y: float) -> float:
        """How far a point is outside the area, along the farther axis."""
        return max(self.left - x, x - self.right, self.top - y, y - self.bottom, 0)


def parse_target(uri: str) -> tuple[str, int, int] | None:
    """Return the file, line and character that a link names, if it is LilyPond's."""
    match = _TEXTEDIT.fullmatch(uri)
    if not match:
        return None
    file = os.fsdecode(unquote_to_bytes(match["file"]))
    return file, int(match["line"]), int(match["char"])


def read_links(page) -> list[Link]:
    """List the links to code on a Poppler page."""
    links = []
    height = page.get_size()[1]
    # Each step gets a variable of its own. The bindings do not keep the parent
    # of a nested structure alive, so mapping.action.uri.uri reads freed memory.
    mappings = page.get_link_mapping()
    for mapping in mappings:
        action = mapping.action
        details = action.uri
        area = mapping.area
        try:
            target = parse_target(details.uri or "")
        except UnicodeDecodeError:
            continue  # not made by LilyPond, which escapes such characters
        if target:
            left, right = sorted((area.x1, area.x2))
            # PDF pages are measured from the bottom.
            top, bottom = sorted((height - area.y1, height - area.y2))
            links.append(Link(left, top, right, bottom, *target))
    return links


def link_at(links: Iterable[Link], x: float, y: float, tolerance: float) -> Link | None:
    """The link under a point, or else the nearest one within the tolerance.

    Areas overlap: a slur's covers the notes below it. The smallest one is the
    most specific, and larger ones can still be clicked elsewhere.
    """
    near = [link for link in links if link.distance(x, y) <= tolerance]
    return min(near, key=lambda link: (link.distance(x, y), link.size), default=None)
