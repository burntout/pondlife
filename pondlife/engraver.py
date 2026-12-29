"""Runs LilyPond on the editor's text without blocking the main loop."""

import os
import re
import shutil
import signal
import stat
import subprocess
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from gi.repository import GLib

from . import sandbox
from .diagnostics import Diagnostic, parse
from .i18n import _


@dataclass
class Result:
    ok: bool
    pdfs: list[bytes] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    log: str = ""
    # Folders outside the sandbox that the score tried to include files from.
    blocked: list[str] = field(default_factory=list)
    # The scratch copy of the text, which is what links in the PDFs refer to.
    source: str = ""


def _output_order(path: Path) -> list:
    """Sort score.pdf, score-1.pdf, score-2.pdf, ... score-10.pdf numerically."""
    return [
        (0, int(part), "") if part.isdigit() else (1, 0, part)
        for part in re.split(r"(\d+)", path.stem)
        if part
    ]


def _read_output(path: Path) -> bytes | None:
    """Read a file made in the sandbox, which may be a trap.

    Code in the score can leave a link to a file it could not read itself, or a
    pipe that would block the application.
    """
    try:
        file = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    with open(file, "rb") as stream:
        if not stat.S_ISREG(os.fstat(file).st_mode):
            return None
        return stream.read()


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
        self._source = ""
        self._folder: str | None = None
        self._readable: list[str] = []

    @staticmethod
    def missing_program() -> str | None:
        """Name the package to install before engraving can work, if any."""
        if shutil.which("lilypond") is None:
            return "lilypond"
        # Never run without the sandbox: that would remove the protection
        # without the user noticing.
        return None if sandbox.available() else "bubblewrap"

    def start(self, text: str, name: str, folder: str | None,
              allowed: Iterable[str] = ()) -> None:
        """Engrave `text`. It can read `folder` and the `allowed` folders."""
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
        self._source = str(source)

        # Without symbolic links, ".." means the same inside the sandbox.
        self._folder = folder = os.path.realpath(folder) if folder else None
        # Point and click links each symbol to its code. It is LilyPond's default.
        command = ["lilypond", "--pdf", "-dpoint-and-click"]
        if folder:
            command += ["-I", folder]
        command += ["-o", str(work / "out" / "score"), str(source)]
        self._readable = [*([folder] if folder else []), *allowed]
        command = sandbox.wrap(command, work / "in", work / "out", self._readable)
        try:
            with open(work / "log", "wb") as log:
                self._process = subprocess.Popen(
                    command,
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=log,
                    env=sandbox.environment(),
                    # Own process group: cancel() must also reach the sandbox's
                    # first process, whose end stops everything else inside.
                    start_new_session=True,
                )
        except OSError as error:
            self._cleanup()
            message = _("Could not start LilyPond: {reason}").format(
                reason=error.strerror)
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
        blocked = sandbox.blocked_folders(log, self._readable, work)
        # Name files as the user knows them, not by their scratch location.
        for prefix in (str(work / "in"), self._folder):
            if prefix:
                log = log.replace(prefix.rstrip("/") + "/", "")
        paths = sorted((work / "out").rglob("*.pdf"), key=_output_order)
        contents = [_read_output(path) for path in paths]
        pdfs = [content for content in contents if content is not None]
        self._cleanup()

        found = parse(log)
        if not ok and not any(d.severity == "error" for d in found):
            last = (log.strip().splitlines() or ["no output"])[-1]
            message = (_("The sandbox failed: {reason}") if last.startswith("bwrap: ")
                       else _("LilyPond failed: {reason}"))
            found.append(Diagnostic("error", message.format(reason=last)))
        self._on_done(Result(ok, pdfs, found, log, blocked, self._source))

    def _cleanup(self) -> None:
        shutil.rmtree(self._workdir, ignore_errors=True)
        self._process = None
        self._workdir = None
        self._watch = 0
