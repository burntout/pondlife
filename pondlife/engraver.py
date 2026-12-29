"""Runs LilyPond on the editor's text without blocking the main loop."""

import os
import re
import shutil
import signal
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from gi.repository import GLib

from .diagnostics import Diagnostic, parse


@dataclass
class Result:
    ok: bool
    pdfs: list[bytes] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    log: str = ""


def _output_order(path: Path) -> list:
    """Sort score.pdf, score-1.pdf, score-2.pdf, ... score-10.pdf numerically."""
    return [
        (0, int(part), "") if part.isdigit() else (1, 0, part)
        for part in re.split(r"(\d+)", path.stem)
        if part
    ]


class Engraver:
    """Holds at most one LilyPond process; a new request replaces the old one.

    LilyPond's result depends only on the latest text, so finishing a run whose
    input is out of date would waste time and could show a stale score.
    """

    def __init__(self, on_done: Callable[[Result], None]):
        self._on_done = on_done
        self._process: subprocess.Popen | None = None
        self._watch = 0
        self._workdir: str | None = None
        self._folder: str | None = None

    @staticmethod
    def available() -> bool:
        return shutil.which("lilypond") is not None

    def start(self, text: str, name: str, folder: str | None) -> None:
        self.cancel()
        # The text goes to a scratch copy, so previewing never writes to the
        # user's file or leaves output beside it. -I keeps relative \include
        # statements working from the scratch location.
        self._workdir = tempfile.mkdtemp(prefix="pondlife-")
        work = Path(self._workdir)
        (work / "in").mkdir()
        (work / "out").mkdir()
        source = work / "in" / name
        source.write_text(text, encoding="utf-8")

        self._folder = folder
        command = ["lilypond", "--pdf", "-dno-point-and-click"]
        if folder:
            command += ["-I", folder]
        command += ["-o", str(work / "out" / "score"), str(source)]
        try:
            with open(work / "log", "wb") as log:
                self._process = subprocess.Popen(
                    command,
                    cwd=work / "in",
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=log,
                    # Untranslated messages, so that they can be parsed.
                    env={**os.environ, "LC_ALL": "C.UTF-8", "LANGUAGE": "C"},
                    # Own process group: cancel() must also reach Ghostscript.
                    start_new_session=True,
                )
        except OSError as error:
            self._cleanup()
            message = f"Could not start LilyPond: {error.strerror}"
            self._on_done(
                Result(False, [], [Diagnostic("error", message)])
            )
            return
        self._watch = GLib.child_watch_add(
            GLib.PRIORITY_DEFAULT, self._process.pid, self._finished
        )

    def cancel(self) -> None:
        if self._process is None:
            return
        GLib.source_remove(self._watch)
        try:
            os.killpg(self._process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self._process.wait()
        self._cleanup()

    def _finished(self, _pid: int, status: int, *_args) -> None:
        work = Path(self._workdir)
        self._process.returncode = os.waitstatus_to_exitcode(status)
        ok = self._process.returncode == 0
        log = (work / "log").read_text(encoding="utf-8", errors="replace")
        # Name files as the user knows them, not by their scratch location.
        for prefix in (str(work / "in"), self._folder):
            if prefix:
                log = log.replace(prefix.rstrip("/") + "/", "")
        paths = sorted((work / "out").rglob("*.pdf"), key=_output_order)
        pdfs = [path.read_bytes() for path in paths]
        self._cleanup()

        found = parse(log)
        if not ok and not any(d.severity == "error" for d in found):
            last = log.strip().splitlines()[-1:] or ["no output"]
            found.append(
                Diagnostic("error", f"LilyPond failed: {last[0]}")
            )
        self._on_done(Result(ok, pdfs, found, log))

    def _cleanup(self) -> None:
        shutil.rmtree(self._workdir, ignore_errors=True)
        self._process = None
        self._workdir = None
        self._watch = 0
