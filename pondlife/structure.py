"""The blocks and Scheme expressions of LilyPond text. Pure functions, no GTK.

This knows only enough of the language to tell code from comments and strings, and to
find which block a piece of code is in.
"""

import re
from dataclasses import dataclass, field

_STRING = r'"(?:\\.|[^"\\])*"'
_TOKEN = re.compile(
    rf"(?P<comment>%\{{.*?%\}}|%[^\n]*)|(?P<string>{_STRING})"
    r"|(?P<command>\\(?:[^\W\d_]+(?:[-_][^\W\d_]+)*|.))"
    r"|(?P<end>\#\})|(?P<scheme>[#$])|(?P<brace>[{}])", re.DOTALL)
_SCHEME_START = re.compile(r"@?[`',]*")
_SCHEME_TOKEN = re.compile(
    rf"{_STRING}|;[^\n]*|\#\|.*?\|\#|\#!.*?!\#|\#\\.[\w-]*"
    r"|(?P<music>\#\{)|(?P<paren>[()])",
    re.DOTALL)
_SCHEME_ATOM = re.compile(rf"{_STRING}|\#\\.[\w-]*|[^\s(){{}}\"]*", re.DOTALL)


class StructureError(ValueError):
    """The text has an unmatched bracket, as is normal halfway through typing."""


@dataclass(eq=False)
class Block:
    """A command with braces, such as \\paper { }, or braces alone."""

    name: str  # the command, or "" for braces alone
    start: int  # of the command
    open: int  # just after the {
    parent: "Block | None"
    end: int = 0  # just after the }
    assigned: bool = False  # to a variable, and so without effect where it stands


@dataclass(eq=False)
class Expression:
    """A Scheme expression, or an \\include, \\version or \\language with its string."""

    start: int
    end: int
    code: str
    parent: Block | None


@dataclass
class Structure:
    code: str  # with comments, strings and Scheme blanked out, at the same offsets
    blocks: list[Block] = field(default_factory=list)  # in the order of the text
    expressions: list[Expression] = field(default_factory=list)
    commands: list[Expression] = field(default_factory=list)


def parse(text: str) -> Structure:
    return _Parser(text).result


class _Parser:
    def __init__(self, text: str):
        self._text = text
        self._blanks: list[tuple[int, int]] = []
        self.result = Structure("")
        self._music(0, None, embedded=False)
        pieces, position = [], 0
        for start, end in sorted(self._blanks):
            if start >= position:
                pieces += [text[position:start], " " * (end - start)]
                position = end
        self.result.code = "".join(pieces) + text[position:]
        self._find_assigned()

    def _music(self, position: int, parent: Block | None, embedded: bool) -> int:
        """Read LilyPond code, up to #} if it is embedded in Scheme."""
        outermost = parent
        command = None  # the latest one, if only space and comments follow it
        last = position
        while token := _TOKEN.search(self._text, position):
            if self._text[last:token.start()].strip():
                command = None
            position = last = token.end()
            kind = token.lastgroup
            if kind == "comment":
                self._blanks.append(token.span())
                continue
            if kind == "command":
                command = token
                continue
            if kind == "string":
                self._blanks.append(token.span())
                if command and command[0] in ("\\include", "\\version", "\\language"):
                    self.result.commands.append(Expression(
                        command.start(), position,
                        self._text[command.start():position], parent))
            elif kind == "scheme":
                position = last = self._scheme(position, parent)
                self._blanks.append((token.start(), position))
                self.result.expressions.append(Expression(
                    token.start(), position, self._text[token.end():position], parent))
            elif kind == "end":
                if embedded and parent is outermost:
                    return position
                raise StructureError
            elif token[0] == "{":
                start = command.start() if command else token.start()
                parent = Block(command[0] if command else "", start, position, parent)
                self.result.blocks.append(parent)
            else:
                if parent is outermost:
                    raise StructureError
                parent.end = position
                parent = parent.parent
            command = None
        if embedded or parent is not outermost:
            raise StructureError
        return len(self._text)

    def _scheme(self, position: int, parent: Block | None) -> int:
        """Return the end of the Scheme expression at `position`."""
        position = _SCHEME_START.match(self._text, position).end()
        vector = self._text.startswith("#(", position)
        if not vector and not self._text.startswith(("(", "#{"), position):
            return _SCHEME_ATOM.match(self._text, position).end()
        # Code in Scheme takes effect only when it runs, so it is in a block of its own.
        inside = Block("#", position, position, parent)
        depth = 0
        while token := _SCHEME_TOKEN.search(self._text, position):
            position = token.end()
            if token["music"]:
                position = self._music(position, inside, embedded=True)
            elif token["paren"]:
                depth += 1 if token[0] == "(" else -1
            else:
                continue
            if depth == 0:
                return position
        raise StructureError

    def _find_assigned(self) -> None:
        previous = None
        for block in self.result.blocks:
            if block.parent is None:
                between = self.result.code[previous.end if previous else 0:block.start]
                block.assigned = "=" in between or bool(
                    previous and previous.name == "\\with" and previous.assigned)
                previous = block
