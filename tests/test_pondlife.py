"""Diagnostics and engraver tests. The engraver tests need LilyPond installed."""

import os
import shutil
import subprocess

import gi
import pytest

gi.require_version("Poppler", "0.18")
from gi.repository import GLib  # noqa: E402

from pondlife import diagnostics  # noqa: E402
from pondlife.engraver import Engraver  # noqa: E402

GOOD = '\\version "2.24.0"\n{ c\'4 d\' e\' f\' }\n'


def test_parse():
    log = (
        "Processing `a.ly'\nParsing...\n"
        "a.ly:2:10: error: not a note name: foo\n{ c4 \n     foo }\n"
        "a.ly:7: warning: no \\version statement found\n"
        'fatal error: failed files: "a.ly"\n'
    )
    error, warning = diagnostics.parse(log)
    assert (error.severity, error.line, error.column) == ("error", 2, 10)
    assert error.message == "not a note name: foo"
    assert (warning.severity, warning.line, warning.column) == ("warning", 7, None)


def engrave(*requests):
    """Start each request in turn; return the results delivered."""
    loop, results = GLib.MainLoop(), []

    def done(result):
        results.append(result)
        loop.quit()

    engraver = Engraver(done)
    for request in requests:
        engraver.start(*request)
    GLib.timeout_add_seconds(60, loop.quit)
    loop.run()
    return results


needs_lilypond = pytest.mark.skipif(
    not shutil.which("lilypond"), reason="LilyPond is not installed"
)


@needs_lilypond
def test_good_score():
    (result,) = engrave((GOOD, "my score.ly", None))
    assert result.ok and not result.diagnostics
    assert [pdf[:5] for pdf in result.pdfs] == [b"%PDF-"]


@needs_lilypond
def test_error_is_located(tmp_path):
    (result,) = engrave((GOOD.replace("e'", "foo"), "a.ly", str(tmp_path)))
    assert not result.ok
    assert (result.diagnostics[0].file, result.diagnostics[0].line) == ("a.ly", 2)


@needs_lilypond
def test_relative_include_and_multiple_books(tmp_path):
    (tmp_path / "part.ily").write_text("tune = { c'1 }\n")
    text = (
        '\\version "2.24.0"\n\\include "part.ily"\n'
        "\\book { \\score { \\tune } }\n"
        '\\book { \\bookOutputName "other" \\score { \\tune } }\n'
    )
    (result,) = engrave((text, "a.ly", str(tmp_path)))
    assert result.ok, result.log
    assert len(result.pdfs) == 2
    assert [p.name for p in tmp_path.iterdir()] == ["part.ily"]


@needs_lilypond
def test_new_request_replaces_running_one():
    endless = '\\version "2.24.0"\n#(let loop () (loop))\n'
    results = engrave((endless, "a.ly", None), (GOOD, "a.ly", None))
    assert len(results) == 1 and results[0].ok
    listing = subprocess.run(
        ["pgrep", "-x", "-P", str(os.getpid()), "lilypond"], capture_output=True
    )
    assert not listing.stdout
