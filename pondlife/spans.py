"""How far a symbol's code extends in LilyPond text. Pure functions, no GTK.

LilyPond says only where the code of a symbol starts. These rules find the end
for common syntax. They do not parse the language, so for unusual code the span
can be too short or too long, but it always starts in the right place.
"""

import re
from collections.abc import Iterable
from itertools import accumulate

_STRING = r'"(?:\\.|[^"\\])*"'
_COMMENT = r"%\{.*?%\}|%[^\n]*"
_STRING_OR_COMMENT = re.compile(rf"{_COMMENT}|(?P<string>{_STRING})", re.DOTALL)
_BLOCK_PART = re.compile(rf"{_COMMENT}|{_STRING}|[{{}}]", re.DOTALL)

# Marks attached to a note: -. -> ^1 and so on, or the -- and __ of lyrics.
_SCRIPT = r"[-_^](?:[-.>^_!+]|[0-9]+)"
# A note, rest, chord name or syllable, with its duration and attached marks.
_WORD = re.compile(rf"(?:{_SCRIPT}|[^\s{{}}\"\\<>()\[\]|~%^_-]|[-_^](?=\w))+")
_COMMAND = re.compile(r"\\(?:[^\W\d_]+(?:[-_][^\W\d_]+)*|.)", re.DOTALL)
_ARGUMENTS = {
    "\\key": re.compile(r"\s+\w+\s*\\[a-z]+"),
    "\\time": re.compile(r"\s+[0-9]+/[0-9]+"),
    "\\tuplet": re.compile(r"\s+[0-9]+/[0-9]+"),
    "\\clef": re.compile(rf"\s+(?:{_STRING}|\w+)"),
    "\\bar": re.compile(rf"\s+{_STRING}"),
    "\\mark": re.compile(rf"\s+(?:{_STRING}|\\default|[0-9]+)"),
    "\\tempo": re.compile(rf"(?:\s+{_STRING})?(?:\s+[0-9]+\.*\s*=\s*[0-9]+(?:-[0-9]+)?)?"),
}
_SPACE = re.compile(r"\s*")


def offset_of(text: str, line: int, character: int) -> int | None:
    """Turn a 1-based line and 0-based character into an offset."""
    # LilyPond ends lines only at \n, unlike str.splitlines and GTK.
    lines = text.split("\n")
    if not 1 <= line <= len(lines) or not 0 <= character < len(lines[line - 1]):
        return None
    return sum(len(before) + 1 for before in lines[:line - 1]) + character


def symbol_spans(
    text: str, places: Iterable[tuple[int, int]]
) -> dict[tuple[int, int], tuple[int, int]]:
    """Find the code at many places, each a 1-based line and 0-based character.

    Places that are not in the text are left out.
    """
    lengths = [len(line) for line in text.split("\n")]
    starts = list(accumulate((length + 1 for length in lengths), initial=0))
    strings = _strings(text)
    return {
        (line, character): _span(text, starts[line - 1] + character, strings)
        for line, character in places
        if 1 <= line <= len(lengths) and 0 <= character < lengths[line - 1]
    }


def symbol_span(text: str, start: int) -> tuple[int, int]:
    """Return the start and end of the code for the symbol linked to `start`."""
    return _span(text, start, _strings(text) if text[start] == '"' else {})


def _span(text: str, start: int, strings: dict[int, tuple[int, int]]) -> tuple[int, int]:
    if text[start] == '"':
        return strings.get(start, (start, start + 1))
    return start, _end(text, start)


def _strings(text: str) -> dict[int, tuple[int, int]]:
    """The span of each string, by the offset of either of its quotes."""
    # The link of a quoted syllable goes to its closing quote.
    return {
        quote: match.span()
        for match in _STRING_OR_COMMENT.finditer(text) if match["string"]
        for quote in (match.start(), match.end() - 1)
    }


def _end(text: str, start: int) -> int:
    script = re.compile(_SCRIPT).match(text, start)
    if script:
        return script.end()
    if text[start] in "-_^" and start + 1 < len(text) and not text[start + 1].isspace():
        return _argument_end(text, start + 1)  # such as ^\fermata or -"text"
    return _argument_end(text, start)


def _argument_end(text: str, start: int) -> int:
    """The end of a string, block, command or word."""
    string = re.compile(_STRING, re.DOTALL).match(text, start)
    if string:
        return string.end()
    if text[start:start + 1] == "{":
        return _block_end(text, start)
    command = _COMMAND.match(text, start)
    if command:
        if command[0] == "\\markup":
            return _markup_end(text, command.end())
        arguments = _ARGUMENTS.get(command[0])
        match = arguments and arguments.match(text, command.end())
        return match.end() if match else command.end()
    word = _WORD.match(text, start)
    return word.end() if word else min(start + 1, len(text))


def _markup_end(text: str, position: int) -> int:
    """The end of a markup, such as \\markup \\bold \\italic { some text }."""
    end = position
    while True:
        position = _SPACE.match(text, end).end()
        command = _COMMAND.match(text, position)
        if not command:
            return _argument_end(text, position) if position < len(text) else end
        end = command.end()


def _block_end(text: str, start: int) -> int:
    depth = 0
    for match in _BLOCK_PART.finditer(text, start):
        depth += {"{": 1, "}": -1}.get(match[0], 0)
        if depth == 0:
            return match.end()
    return start + 1
