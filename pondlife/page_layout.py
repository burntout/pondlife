"""Reads and changes the page layout settings in LilyPond text. No GTK.

The settings are ordinary LilyPond code, so a score looks the same in other programs.
"""

import re
from dataclasses import dataclass

from .structure import Block, Expression, Structure, StructureError, parse

PORTRAIT, LANDSCAPE = "portrait", "landscape"
_DEFAULT_PAPER = "a4"
_SUFFIX = "landscape"

_PAPER_SIZE = re.compile(
    r'(?P<before>\(\s*set-(?:default-)?paper-size\s+")(?P<name>[^"]*)"'
    r"(?P<turned>\s+'landscape)?\s*\)")
_STAFF_SIZE = re.compile(r"\(\s*set-global-staff-size\s+(?P<value>[0-9.]+)\s*\)")
_BARS_PER_LINE = re.compile(r"\(\s*bars-per-line\s+(?P<value>[0-9]+)\s*\)")

# LilyPond has no setting for this. Permissions are changed one step late, once
# LilyPond's own rules have had their say. It fails if the first or the last column of
# a score loses its permission, so those two are never changed.
_BARS_FIRST = "% Bars per line, set by PondLife: start"
_BARS_LAST = "% Bars per line, set by PondLife: end"
_BARS_CODE = _BARS_FIRST + r"""
% This decides every line break, except where a \pageBreak or a cadenza is.
% Other \break commands have no effect. A line is longer if a note or a beam
% crosses the bar line where it would end.
#(define (bars-per-line count)
   (lambda (context)
     (let ((bars 0) (first #t) (last-start #f) (column #f) (action #f))
       (define (get name) (ly:context-property context name #f))
       (make-engraver
        (acknowledgers
         ((paper-column-interface engraver grob source-engraver)
          (if (eq? #t (ly:grob-property grob 'non-musical))
              (let* ((now (ly:moment-main (ly:context-current-moment context)))
                     (position (get 'measurePosition))
                     (start (and (get 'timing)
                                 (ly:moment? position)
                                 (zero? (ly:moment-main position))
                                 (not (equal? now last-start)))))
                (if start (set! last-start now))
                ;; An upbeat does not count as a bar.
                (cond ((and first (not start)) (set! bars -1))
                      ((and start (not first)) (set! bars (1+ bars))))
                (set! action
                      (cond ((or first (< count 1) (not (get 'timing))) #f)
                            ((and start (>= bars count)) 'break)
                            (else 'forbid)))
                (set! column grob)
                (set! first #f)))))
        ((start-translation-timestep engraver)
         (if column
             (cond ((eq? 'force (ly:grob-property column 'page-break-permission))
                    (set! bars 0))
                   ((eq? action 'forbid)
                    (ly:grob-set-property! column 'line-break-permission '()))
                   ((and (eq? action 'break)
                         (symbol? (ly:grob-property column 'line-break-permission)))
                    (ly:grob-set-property! column 'line-break-permission 'force)
                    (set! bars 0))))
         (set! column #f))))))
\layout { \context { \Score \consists #(bars-per-line COUNT) } }
""" + _BARS_LAST


@dataclass(frozen=True)
class Edit:
    """Replaces the text from `start` to `end`."""

    start: int
    end: int
    text: str


@dataclass(frozen=True)
class PageLayout:
    # None if the code sets the paper size in a way that can't be changed here.
    orientation: str | None = PORTRAIT
    # None stands for LilyPond's own choice from here on.
    staff_size: float | None = None
    lines_per_page: int | None = None
    bars_per_line: int | None = None


def read(text: str) -> PageLayout | None:
    """Return the settings in the text, or None if it has an unmatched bracket."""
    try:
        score = _Score(text)
    except StructureError:
        return None
    return PageLayout(
        orientation=score.orientation(),
        staff_size=score.staff_size(),
        lines_per_page=score.lines_per_page(),
        bars_per_line=score.bars_per_line(),
    )


def changes(text: str, setting: str, value) -> list[Edit]:
    """The edits that give a field of PageLayout a new value, in the order of the text."""
    try:
        score = _Score(text)
    except StructureError:
        return []
    edits = getattr(score, f"set_{setting}")(value)
    return sorted(edits, key=lambda edit: edit.start)


def apply(text: str, edits: list[Edit]) -> str:
    for edit in reversed(edits):
        text = text[:edit.start] + edit.text + text[edit.end:]
    return text


def _outermost(items: list) -> list:
    """The items that apply to the whole file come first, as the panel shows one value."""
    return sorted(items, key=lambda item: not _is_global(item))


def _is_global(item: Expression) -> bool:
    paper = item.parent
    return paper is None or (paper.parent is None and not paper.assigned)


def _number(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


class _Score:
    def __init__(self, text: str):
        self.text = text
        self.structure: Structure = parse(text)
        blocks = self.structure.blocks
        self.papers = [block for block in blocks if block.name == "\\paper"]
        top = [block for block in blocks if block.parent is None and not block.assigned]
        # A \book is engraved as soon as it ends, with the settings up to there.
        self.first_book = min(
            (block.start for block in top if block.name == "\\book"), default=len(text))
        self.first_music = min(
            (block.start for block in top
             if block.name not in ("\\paper", "\\header", "\\layout", "\\midi")),
            default=len(text))

    # --- Orientation ------------------------------------------------------

    def _paper_sizes(self) -> list[tuple[Expression, re.Match | None]]:
        """The expressions that set a paper size, with None for unusual ones."""
        return [(item, _PAPER_SIZE.fullmatch(item.code))
                for item in _outermost(self.structure.expressions)
                if re.match(r"\(\s*set-(default-)?paper-size\b", item.code)]

    def orientation(self) -> str | None:
        sizes = self._paper_sizes()
        if (any(match is None for _item, match in sizes)
                or self._assignments(r"paper-(?:width|height)")):
            return None
        for _item, match in sizes:
            turned = match["name"].endswith(_SUFFIX) or match["turned"]
            return LANDSCAPE if turned else PORTRAIT
        return PORTRAIT

    def set_orientation(self, value: str) -> list[Edit]:
        if self.orientation() is None:
            return []
        suffix = _SUFFIX if value == LANDSCAPE else ""
        edits = []
        sizes = self._paper_sizes()
        for item, match in sizes:
            # The other form, "a4" 'landscape, turns the music on an upright page.
            name = match["name"].removesuffix(_SUFFIX) + suffix
            code = self.text[item.start:item.end - len(item.code)]
            edits.append(Edit(item.start, item.end, f'{code}{match["before"]}{name}")'))
        if value == LANDSCAPE and not any(_is_global(item) for item, _match in sizes):
            edits.append(self._add_to_paper(
                f'#(set-paper-size "{_DEFAULT_PAPER}{suffix}")'))
        return edits

    # --- Staff size -------------------------------------------------------

    def _staff_sizes(self) -> list[tuple[Expression, re.Match]]:
        return [(item, match) for item in _outermost(self.structure.expressions)
                if (match := _STAFF_SIZE.fullmatch(item.code))]

    def staff_size(self) -> float | None:
        for _item, match in self._staff_sizes():
            return _number(match["value"])
        return None

    def set_staff_size(self, value: float | None) -> list[Edit]:
        sizes = self._staff_sizes()
        if value is None:
            return [self._remove(item) for item, _match in sizes]
        if not sizes:
            return [self._add_outside(f"#(set-global-staff-size {value:g})")]
        return [self._replace_value(item, match, f"{value:g}") for item, match in sizes]

    # --- Lines per page ---------------------------------------------------

    def lines_per_page(self) -> int | None:
        for _item, value in self._assignments("systems-per-page"):
            match = re.fullmatch(r"#?([0-9]+)", value)
            return int(match[1]) if match else None
        return None

    def set_lines_per_page(self, value: int | None) -> list[Edit]:
        found = [item for item, _value in self._assignments("systems-per-page")]
        if value is None:
            # A block that was added only for this setting goes too.
            return [self._remove(
                item.parent if self._is_all_of(item.parent, item) else item)
                for item in found]
        code = f"systems-per-page = {value}"
        edits = [Edit(item.start, item.end, code) for item in found]
        if not any(_is_global(item) for item in found):
            edits.append(self._add_to_paper(code))
        return edits

    # --- Bars per line ----------------------------------------------------

    def _bar_counts(self) -> list[tuple[Expression, re.Match]]:
        return [(item, match) for item in self.structure.expressions
                if (match := _BARS_PER_LINE.fullmatch(item.code))]

    def bars_per_line(self) -> int | None:
        for _item, match in self._bar_counts():
            return int(match["value"]) or None
        return None

    def set_bars_per_line(self, value: int | None) -> list[Edit]:
        counts = self._bar_counts()
        if value is None:
            start = self.text.find(_BARS_FIRST)
            end = self.text.find(_BARS_LAST, start)
            if (0 <= start < end and len(counts) == 1
                    and start < counts[0][0].start < end):
                return [self._remove(
                    Expression(start, end + len(_BARS_LAST), "", None))]
            value = 0  # someone has rearranged the code, so only turn it off
        elif not counts:
            return [self._add_before_music(_BARS_CODE.replace("COUNT", str(value)))]
        return [self._replace_value(item, match, str(value)) for item, match in counts]

    # --- Finding and adding code ------------------------------------------

    def _assignments(self, name: str) -> list[tuple[Expression, str]]:
        """Settings such as `indent = 0` in \\paper blocks, with their values."""
        # The value can be Scheme, which is blank in the structure's code.
        pattern = re.compile(rf"(?<![\w.-]){name}\s*=")
        value = re.compile(r"[^\s}]+")
        schemes = {item.start: item.end for item in self.structure.expressions}
        found = []
        for block in self.papers:
            for match in pattern.finditer(self.structure.code, block.open, block.end):
                equals = self.structure.code.index("=", match.start())
                start = re.compile(r"\s*").match(self.text, equals + 1).end()
                plain = value.match(self.text, start)
                end = schemes.get(start) or (plain.end() if plain else start)
                found.append((Expression(match.start(), end,
                                         self.text[match.start():end], block),
                              self.text[start:end]))
        found.sort(key=lambda item: not _is_global(item[0]))
        return found

    def _is_all_of(self, block: Block, item: Expression) -> bool:
        inside = self.text[block.open:item.start] + self.text[item.end:block.end - 1]
        return not inside.strip()

    def _add_to_paper(self, code: str) -> Edit:
        """Add a setting that applies to the whole file."""
        # At the start of the first block, since setting the paper size there resets
        # the margins that come before it.
        for block in self.papers:
            if (block.parent is None and not block.assigned
                    and block.start < self.first_book):
                return self._add_to_block(block, code)
        return self._add_outside(f"\\paper {{\n  {code}\n}}")

    def _add_to_block(self, block: Block, code: str) -> Edit:
        line_end = self._free_line_end(block.open)
        if line_end is None:
            return Edit(block.open, block.open, f" {code}")
        following = re.compile(r"\s*\n([ \t]*)[^\s}]").match(self.text, line_end)
        indent = following[1] if following else self._indent(block.start) + "  "
        return Edit(line_end, line_end, f"\n{indent}{code}")

    def _add_outside(self, code: str) -> Edit:
        """Add code after the lines at the top such as \\version, before any music."""
        before = min([self.first_music, *(paper.start for paper in self.papers)])
        items = [*self.structure.commands,
                 *(item for item in self.structure.expressions
                   if re.match(r"\(\s*set-", item.code))]
        end = max((item.end for item in items
                   if item.parent is None and item.end <= before), default=0)
        if end == 0:
            return Edit(0, 0, f"{code}\n\n")
        line_end = self._free_line_end(end)
        if line_end is None:
            return Edit(end, end, f"\n\n{code}\n")
        return Edit(line_end, line_end, f"\n\n{code}")

    def _add_before_music(self, code: str) -> Edit:
        """Add long code just before the music starts, or else where the file starts."""
        top = [item for item in (*self.structure.blocks, *self.structure.expressions,
                                 *self.structure.commands)
               if item.parent is None]
        end = max((item.end for item in top if item.end <= self.first_music), default=0)
        starts = [block.start for block in self.structure.blocks
                  if block.start == self.first_music
                  and block.name in ("\\book", "\\bookpart", "\\score")]
        line_end = self._free_line_end(end) if end else None
        # Anything in between might be music without braces, such as a variable.
        if (starts and line_end is not None
                and not self.structure.code[end:self.first_music].strip()):
            return Edit(line_end, line_end, f"\n\n{code}")
        return self._add_outside(code)

    @staticmethod
    def _replace_value(item: Expression, match: re.Match, value: str) -> Edit:
        """Replace the group `value` of a match in the code of a Scheme expression."""
        start = item.end - len(item.code)
        return Edit(start + match.start("value"), start + match.end("value"), value)

    def _remove(self, item: Expression | Block) -> Edit:
        """Remove code, with its line if nothing else is on it."""
        start, end = item.start, item.end
        line_start = self.text.rfind("\n", 0, start) + 1
        line_end = self.text.find("\n", end)
        line_end = len(self.text) if line_end < 0 else line_end
        if self.text[line_start:start].strip() or self.text[end:line_end].strip():
            space = re.compile(r"[ \t]*").match(self.text, end)
            return Edit(start, space.end(), "")
        start, end = line_start, min(line_end + 1, len(self.text))
        # Not two blank lines in a row where there was one on each side.
        if (re.search(r"\n[ \t]*\n\Z", self.text[:start])
                and re.compile(r"[ \t]*(?:\n|\Z)").match(self.text, end)):
            start = self.text.rfind("\n", 0, start - 1) + 1
        return Edit(start, end, "")

    def _free_line_end(self, position: int) -> int | None:
        """The end of the line, if only a one-line comment follows `position`."""
        end = self.text.find("\n", position)
        end = len(self.text) if end < 0 else end
        rest = self.text[position:end].lstrip()
        return end if not rest or re.match(r"%(?!\{)", rest) else None

    def _indent(self, position: int) -> str:
        start = self.text.rfind("\n", 0, position) + 1
        return re.match(r"[ \t]*", self.text[start:])[0]
