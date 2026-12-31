"""Which keywords can be typed at a place in LilyPond text. Pure functions, no GTK.

The keywords come from data/keywords.json, which packaging/update-keywords.py makes by
trying each keyword in each block. This module finds out which block the cursor is in.
Unlike structure.py, it accepts text that is not finished, since completion is of use
only while typing.
"""

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .structure import SCHEME_ATOM, SCHEME_START, SCHEME_TOKEN

_NAME = r"[^\W\d_]+(?:[-_][^\W\d_]+)*"
_TYPED = re.compile(rf"\\?{_NAME}[-_]?\Z|\\\Z")
_TOKEN = re.compile(
    r"(?P<unfinished>%\{(?!.*?%\}).*|%(?!\{)[^\n]*\Z|\"(?:\\.|[^\"\\])*\Z)"
    r"|(?P<comment>%\{.*?%\}|%[^\n]*)|(?P<string>\"(?:\\.|[^\"\\])*\")"
    rf"|(?P<command>\\(?:{_NAME}|.))|(?P<scheme>[#$])"
    r"|(?P<open>\{|<<)|(?P<close>\}|>>)|(?P<assign>=)|(?P<word>\w+)", re.DOTALL)
_ASSIGNED = re.compile(rf"({_NAME})\s*\Z")
_FUNCTION = re.compile(r"\(define-(?:music|event)-function\b")
_MARKUP_COMMAND = re.compile(r"\(define-markup-(?:list-)?command\s*\(\s*([^\s()]+)")
_SET = re.compile(r"\\(?:set|unset)\s+(?P<context>[A-Z][A-Za-z]*\.)?\Z")

# The block that follows a command. Others, such as \relative, continue the block that
# they are in.
_BLOCKS = {
    **{name: name for name in ("header", "paper", "layout", "midi", "score", "book",
                               "bookpart", "with", "markup")},
    "markuplist": "markup", "notemode": "music",
    "lyricmode": "lyrics", "lyrics": "lyrics", "addlyrics": "lyrics", "lyricsto": "lyrics",
    "chordmode": "chords", "chords": "chords", "drummode": "drums", "drums": "drums",
    "figuremode": "figures", "figures": "figures",
}
_MUSIC = {"music", "lyrics", "chords", "drums", "figures"}
_NESTING = _MUSIC | {"markup"}  # blocks in which braces alone change nothing

# The names that are assigned to in a block, and so have no backslash.
_FIELDS = {
    "header": """arranger composer copyright dedication instrument meter opus piece poet
        subsubtitle subtitle tagline title""",
    "paper": """annotate-spacing binding-offset blank-last-page-penalty blank-page-penalty
        bookTitleMarkup bottom-margin check-consistency evenFooterMarkup evenHeaderMarkup
        first-page-number footnote-separator-markup horizontal-shift indent inner-margin
        last-bottom-spacing left-margin line-width markup-markup-spacing
        markup-system-spacing max-systems-per-page min-systems-per-page oddFooterMarkup
        oddHeaderMarkup outer-margin page-breaking page-count page-number-type
        page-spacing-weight paper-height paper-width print-all-headers
        print-first-page-number print-page-number ragged-bottom ragged-last
        ragged-last-bottom ragged-right right-margin score-markup-spacing
        score-system-spacing scoreTitleMarkup short-indent system-count
        system-separator-markup system-system-spacing systems-per-page top-margin
        top-markup-spacing top-system-spacing two-sided""",
    "layout": "indent line-width ragged-last ragged-right short-indent system-count",
}


@cache
def _keywords() -> dict:
    path = Path(__file__).parent / "data" / "keywords.json"
    return json.loads(path.read_text(encoding="utf-8"))


@cache
def _commands(block: str) -> frozenset[str]:
    return frozenset(_keywords()["commands"][block])


@dataclass
class Place:
    block: str  # a key of the "commands" in keywords.json
    last: str  # the token before, or its kind if it is a comment, string or Scheme
    variables: dict[str, frozenset[str]]  # with the blocks that each can stand in


@dataclass
class Completion:
    start: int  # of the word being typed, which the chosen name replaces
    names: list[str]


def complete(text: str, cursor: int) -> Completion:
    """The names that can stand at the cursor and start with what is typed there."""
    nothing = Completion(cursor, [])
    before = text[:cursor]
    if re.match(r"\w", text[cursor:]):
        return nothing  # inside a word
    typed = _TYPED.search(before)
    start = typed.start() if typed else cursor
    word = before[start:]
    before = before[:start]
    if word.startswith("\\"):
        if (len(before) - len(before.rstrip("\\"))) % 2:
            return nothing  # the second half of \\, which separates voices
    elif re.search(r"[\w\\'.,-]\Z", before):
        if not _SET.search(before):
            return nothing  # part of a note or a number, or a property of a property
    place = find_place(before)
    if place is None:
        return nothing
    if word.startswith("\\"):
        names = _command_names(place)
    else:
        names = _bare_names(before, place)
        if not word and not names:
            names = _command_names(place)
    folded = word.casefold()
    return Completion(start, sorted(
        (name for name in names if name.casefold().startswith(folded)),
        # What is typed exactly comes before what differs in upper and lower case.
        key=lambda name: (not name.startswith(word), name.casefold(), name)))


def _command_names(place: Place) -> list[str]:
    names = _commands(place.block) | {
        name for name, blocks in place.variables.items() if place.block in blocks}
    return ["\\" + name for name in names]


def _bare_names(before: str, place: Place) -> list[str]:
    """The names without a backslash that fit after the text `before`."""
    keywords = _keywords()
    if place.block != "markup":
        if setting := _SET.search(before):
            return keywords["properties"] + (
                [] if setting["context"] else keywords["contexts"])
        if place.last in ("\\new", "\\change") or (
                place.last == "\\context" and place.block not in ("layout", "midi")):
            return keywords["contexts"]
    # Only where an assignment can start, and not in its value.
    rest = before.rstrip()
    if rest.endswith("=") or not (
            "\n" in before[len(rest):] or place.last in ("{", "}", "string", "scheme")):
        return []
    if place.block in ("with", "context"):
        return keywords["properties"]
    return _FIELDS.get(place.block, "").split()


def find_place(text: str) -> Place | None:
    """Where the end of the text is, or None in a comment, a string or Scheme."""
    stack = [("", "file")]  # the open brackets, each with the block inside it
    pending = None  # the block that the next bracket opens
    variables = {name: frozenset({"markup"}) for name in _MARKUP_COMMAND.findall(text)}
    assigning = None  # the variable whose value comes next
    last = ""
    position = 0
    while True:
        bracket, block = stack[-1]
        if bracket == "(":
            token = SCHEME_TOKEN.search(text, position)
            if not token:
                return None
            position = token.end()
            if token["music"]:
                stack.append(("#{", "music"))
            elif token[0] == "(":
                stack.append(("(", block))
            elif token[0] == ")":
                stack.pop()
            continue

        token = _TOKEN.search(text, position)
        if not token:
            break
        kind = token.lastgroup
        if kind == "unfinished":
            return None
        if bracket == "#{" and text.startswith("#}", token.start()):
            stack.pop()
            position = token.start() + 2
            pending = None
            continue
        position = token.end()
        if kind == "comment":
            continue
        if assigning and kind != "assign":
            if blocks := _blocks_of_value(text, token, variables):
                variables[assigning] = blocks
            assigning = None
        last = token[0] if kind not in ("string", "scheme") else kind

        if kind == "command":
            name = token[0][1:]
            if "markup" in (pending, block if pending is None else None):
                if name == "score":
                    pending = "score"
            elif name == "context":
                pending = "context" if block in ("layout", "midi") else None
            elif name in ("new", "change"):
                pending = None
            else:
                pending = _BLOCKS.get(name, pending)
        elif kind == "scheme":
            position = SCHEME_START.match(text, position).end()
            if text.startswith("#(", position):  # a vector
                position += 1
            if text.startswith("(", position):
                stack.append(("(", block))
                position += 1
            elif text.startswith("#{", position):
                stack.append(("#{", "music"))
                position += 2
            else:
                position = SCHEME_ATOM.match(text, position).end()
                if position == len(text):
                    return None
        elif kind == "open":
            stack.append((token[0], pending or (
                block if block in _NESTING else "music")))
            pending = None
        elif kind == "close":
            opening = {"}": "{", ">>": "<<"}[token[0]]
            # An accent before a chord's end also looks like >>, so it may match nothing.
            # A } also ends each << that was left open.
            for index in range(len(stack) - 1, 0, -1):
                if stack[index][0] == opening:
                    del stack[index:]
                    pending = None
                    break
                if stack[index][0] != "<<":
                    break
        elif kind == "assign":
            pending = None
            line = text.rfind("\n", 0, token.start()) + 1
            name = _ASSIGNED.search(text, line, token.start())
            assigning = name[1] if name and len(stack) == 1 else None
        elif pending == "markup":  # a string or word is all of an unbraced \markup
            pending = None
    return Place(pending if pending in _NESTING else stack[-1][1], last, variables)


def _blocks_of_value(text: str, token: re.Match, variables: dict) -> frozenset[str]:
    """The blocks in which a variable can stand, from the first token of its value."""
    kind = token.lastgroup
    if kind == "open" or (
            kind == "scheme" and _FUNCTION.match(text, token.end())):
        name = "relative"  # any music can stand in the same places
    elif kind == "string":
        return frozenset({"header", "markup"})
    elif kind == "command":
        name = token[0][1:]
    else:
        return frozenset()
    if name in variables:
        return variables[name]
    inside = {"with": {"with", "context"}, "markup": {"markup"}, "header": {"header"},
              "paper": {"paper"}, "layout": {"layout"}, "midi": {"midi"}}
    return frozenset(inside.get(name, ())) | {
        block for block in _keywords()["commands"] if name in _commands(block)}
