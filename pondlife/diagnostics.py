"""Parsing of LilyPond's stderr. Pure functions, no GTK."""

import re
from dataclasses import dataclass

# "file.ly:12:5: error: message" (the column is absent from some messages).
_LOCATED = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):(?:(?P<col>\d+):)? "
    r"(?P<kind>fatal error|programming error|error|warning): (?P<msg>.*)$"
)
_BARE = re.compile(
    r"^(?P<kind>fatal error|programming error|error|warning): (?P<msg>.*)$"
)

_SEVERITY = {
    "fatal error": "error",
    "error": "error",
    "warning": "warning",
    # LilyPond's own complaints about its internals; the score is still produced.
    "programming error": "warning",
}


@dataclass(frozen=True)
class Diagnostic:
    severity: str  # "error" or "warning"
    message: str
    file: str | None = None
    line: int | None = None  # 1-based, as printed
    column: int | None = None  # 1-based, as printed


def parse(log: str) -> list[Diagnostic]:
    found: list[Diagnostic] = []
    for text in log.splitlines():
        match = _LOCATED.match(text) or _BARE.match(text)
        if not match:
            continue
        groups = match.groupdict()
        # This only restates that an earlier, more specific error happened.
        if groups["msg"].startswith("failed files:"):
            continue
        item = Diagnostic(
            severity=_SEVERITY[groups["kind"]],
            message=groups["msg"],
            file=groups.get("file"),
            line=int(groups["line"]) if groups.get("line") else None,
            column=int(groups["col"]) if groups.get("col") else None,
        )
        if item not in found:
            found.append(item)
    return found
