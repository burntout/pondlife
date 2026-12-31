#!/usr/bin/python3
"""Finds out which LilyPond keywords work in which block, by trying them all.

Writes pondlife/data/keywords.json, which the code completion reads. Run it to support a
new version of LilyPond. It needs LilyPond, and takes a few minutes:

    packaging/update-keywords.py
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "pondlife" / "data" / "keywords.json"
VERSION = '\\version "2.24.0"'
BATCH = 250  # files per process, since most of a short run is LilyPond starting up

# Each block, with places in it where a keyword can stand and the code that ends it.
PLACES = {
    "file": (["", "{ c'1 }", "x = \\new Staff"], ""),
    "book": (["\\book {", "\\book { { c'1 }", "\\book { \\new Staff"], "}"),
    "bookpart": (["\\bookpart {", "\\bookpart { { c'1 }", "\\bookpart { \\new Staff"],
                 "}"),
    "score": (["\\score { { c'1 }", "\\score {", "\\score { \\new Staff"], "}"),
    "header": (["\\header {"], "}"),
    "paper": (["\\paper {", "\\paper { indent = 1"], "}"),
    "layout": (["\\layout {", "\\layout { indent = 1"], "}"),
    "midi": (["\\midi {"], "}"),
    "context": (["\\layout { \\context {"], "} }"),
    "with": (["x = \\new Staff \\with {"], "} { c'1 }"),
    "music": (["x = { c'4", "x = {", "x = { c'", "x = { \\new Staff",
               "x = { \\repeat volta 2 { c'4 }"], "}"),
    "lyrics": (["x = \\lyricmode { a4", "x = \\lyricmode {",
                "x = \\lyricmode { \\repeat unfold 2 { a4 }"], "}"),
    "chords": (["x = \\chordmode { c4", "x = \\chordmode { c", "x = \\chordmode {",
                "x = \\chordmode { \\repeat volta 2 { c4 }"], "}"),
    "drums": (["x = \\drummode { bd4", "x = \\drummode { bd", "x = \\drummode {",
               "x = \\drummode { \\new DrumStaff",
               "x = \\drummode { \\repeat volta 2 { bd4 }"], "}"),
    "figures": (["x = \\figuremode { <6>4", "x = \\figuremode {",
                 "x = \\figuremode { <6"], "}"),
    "markup": (["x = \\markup {"], "}"),
}
MUSIC = {"music", "lyrics", "chords", "drums", "figures"}
OUTER = {"file", "book", "bookpart", "score"}
SETTINGS = {"layout", "midi", "context", "with"}

# Names that exist for LilyPond's own use, or only for Scheme code.
INTERNAL = re.compile(
    r"\$|handler|^(toplevel|deprecate|previous-|dash[A-Z]|Internal|maininput$|default-"
    r"|instrument-definitions|input-file-name|partCombineListener|grobdescriptions"
    r"|inherit-acceptability|property[A-Z]|languageSaveAndChange|languageRestore"
    r"|settingsFrom|beamExceptions|Global$)|(Markup|Music|-internal|-recursive)$")
MUSICAL = {"applyMusic", "displayMusic", "displayLilyMusic", "magnifyMusic",
           "parallelMusic"}  # end like internal names, but are not
PAGES = {"pageBreak", "noPageBreak", "pageTurn", "noPageTurn", "allowPageTurn", "label",
         "tocItem", "markup"}  # commands that work between scores
MODES = {"major", "minor", "ionian", "dorian", "phrygian", "lydian", "mixolydian",
         "aeolian", "locrian"}
DIRECTIONS = {"up", "down", "left", "right", "center"}
UNITS = {"mm", "cm", "in", "pt", "bp"}
PAPER = UNITS | {"include", "markup"}  # music is no use there, though it is accepted

DUMP = r"""
#(define (show . items) (format #t "@@ ~{~a ~}\n" items))
#(define (kind value)
  (cond ((ly:music-function? value) 'function)
        ((ly:event? value) 'event)
        ((ly:music? value) (if (null? (ly:get-context-mods
                                       (context-mod-from-music value)))
                               'music 'setting))
        ((ly:context-mod? value) 'mod)
        ((ly:duration? value) 'duration)
        (else 'other)))
#(define (predicate p) (procedure-name (if (pair? p) (car p) p)))
#(module-for-each
  (lambda (name variable)
    (let ((value (variable-ref variable)))
      (show 'name name (kind value)
            (if (ly:music-function? value)
                (map predicate (cdr (ly:music-function-signature value))) ""))))
  (current-module))
#(for-each (lambda (item) (show 'context (car item)))
           (ly:output-description $defaultlayout))
#(for-each (lambda (name) (show 'property name)) all-user-translation-properties)
#(show 'data (ly:get-option 'datadir))
"""

# Functions that can also set up a context, with arguments to try them with.
SETTING_FUNCTIONS = {
    "accidentalStyle": "modern", "omit": "Clef", "hide": "Clef", "magnifyStaff": "2/3",
    "once": "\\override Stem.length = 5", "undo": "\\omit Clef",
    "temporary": "\\override Stem.length = 5", "ottava": "1", "time": "3/4",
    "clef": "bass", "key": "c \\major",
    "slurDashPattern": "0.5 0.5", "tieDashPattern": "0.5 0.5",
    "phrasingSlurDashPattern": "0.5 0.5", "transposition": "bes",
    "overrideTimeSignatureSettings": "4/4 1/4 3,1 #'()",
    "revertTimeSignatureSettings": "4/4", "overrideProperty": "Stem.length 5",
    "applyContext": "#(lambda (c) #t)", "compoundMeter": "#'(3 8)",
    "ambitusAfter": "key-signature",
}


def lilypond(folder: Path, *files: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["lilypond", "-dno-print-pages", "-dbackend=null", *files], cwd=folder,
        capture_output=True, text=True, errors="replace", timeout=300)


def errors(log: str) -> dict[str, bool]:
    """Whether each file has a problem on line 3, which holds the keyword."""
    parts = re.split(r"Processing `(.*?)'", log)
    return {name: bool(re.search(r"\.ly:3:\d+: (fatal )?(error|warning)", text))
            for name, text in zip(parts[1::2], parts[2::2])}


def try_all(folder: Path, files: list[str]) -> dict[str, bool]:
    def batch(names: list[str]) -> dict[str, bool]:
        found = {}
        while names:
            new = errors(lilypond(folder, *names).stderr)
            if not new:
                raise RuntimeError(f"LilyPond did not read {names[0]}")
            found |= new
            names = names[len(new):]  # some mistakes end the whole run
        return found

    count = len(files) // BATCH + 1
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        results = pool.map(batch, [files[i::count] for i in range(count)])
        return {name: wrong for result in results for name, wrong in result.items()}


def main() -> int:
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        (folder / "dump.ly").write_text(f"{VERSION}\n{DUMP}")
        dump = lilypond(folder, "dump.ly")
        rows = [line.split(None, 3)[1:] for line in dump.stdout.splitlines()
                if line.startswith("@@ ")]
        if dump.returncode or not rows:
            print(dump.stderr, file=sys.stderr)
            return 1
        kinds = {row[1]: row[2].split()[0] for row in rows if row[0] == "name"}
        takes_music = {row[1] for row in rows if row[0] == "name" and "music?" in row[2]}
        contexts = sorted(row[1] for row in rows if row[0] == "context"
                          and not INTERNAL.search(row[1]))
        properties = sorted(row[1] for row in rows if row[0] == "property")
        (data,) = (row[1] for row in rows if row[0] == "data")

        # This list, made for the Vim editor, also has the words of the grammar and the
        # markup commands, which are not variables.
        listed = Path(data, "vim", "syntax", "lilypond-words").read_text()
        words = {*re.findall(r"^\\\\(\S+)", listed, re.M), "with"}  # it lacks this one
        names = {name for name in {*kinds, *words}
                 if re.fullmatch(r"[A-Za-z]+([-_][A-Za-z]+)*", name)
                 and (name in MUSICAL or not INTERNAL.search(name))}

        files = []
        for block, (places, end) in PLACES.items():
            for index, place in enumerate(places):
                for name in names | set(contexts):
                    file = f"{block}~{index}~{name}.ly"
                    (folder / file).write_text(
                        f"{VERSION}\n{place}\n\\{name}\n%\n{end}\n")
                    files.append(file)
        for name, value in SETTING_FUNCTIONS.items():
            file = f"setting~0~{name}.ly"
            (folder / file).write_text(
                f"{VERSION}\nx = \\new Staff \\with {{\n\\{name} {value}\n}} {{ c'1 }}\n")
            files.append(file)
        found = defaultdict(set)
        for file, wrong in try_all(folder, files).items():
            block, _index, name = file.removesuffix(".ly").split("~")
            if not wrong:
                found[block].add(name)

    def useful(block: str, name: str) -> bool:
        """Whether an accepted keyword also has an effect."""
        kind = kinds.get(name)
        if name in contexts:
            return block == "context"
        if name == "version":
            return block == "file"
        if block in OUTER:
            if kind == "function":
                return (name in takes_music or name in PAGES
                        or block == "file" and name in void
                        or block == "book" and name.startswith("bookOutput"))
            return kind is None or name in PAGES
        if block == "header":
            return kind is None
        if block == "paper":
            return name in PAPER
        if block in SETTINGS:
            if kind == "function":
                return name in found["setting"] or (
                    name == "enablePolymeter" and block in ("layout", "midi"))
            return (kind in ("setting", "mod") or name in setup
                    or block == "layout" and name in UNITS
                    or block == "midi" and name == "tempo")
        if block == "markup":
            return name in words and name not in void
        return kind != "function" or name not in void

    # Without a result, a function is accepted even where only a value can stand.
    void = {name for name in found["header"] if kinds.get(name) == "function"}
    # Of the grammar's words, music is accepted too, but does not set up a context.
    setup = {"include", "set", "unset", "override", "revert", "context", "consists",
             "remove", "name", "alias", "type", "accepts", "denies", "defaultchild",
             "description"}
    blocks = {block: {name for name in found[block] if useful(block, name)}
              for block in PLACES}
    values = DIRECTIONS | {name for name in kinds if name.endswith("-tuning")}
    for block in MUSIC | SETTINGS - {"midi"}:
        blocks[block] |= values  # after "=", as in \set Staff.stringTunings = \viola-tuning
    for block in SETTINGS - {"midi"}:
        blocks[block].add("markup")  # after "=", as in instrumentName = \markup
    blocks["music"] |= MODES | {"default"}
    for block in PLACES:
        print(f"{block}: {len(blocks[block])} keywords", file=sys.stderr)

    OUTPUT.write_text(json.dumps({
        "commands": {block: sorted(names) for block, names in blocks.items()},
        "contexts": contexts,
        "properties": properties,
    }, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
