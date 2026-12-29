"""The bubblewrap sandbox around LilyPond. No GTK.

A score can contain Scheme code, which LilyPond runs with the user's
permissions. The sandbox starts from an empty file system and adds only what
engraving needs, so anything not listed here does not exist for that code.
"""

import os
import re
import shutil
import tempfile
from pathlib import Path

LILYPOND_SUFFIXES = (".ly", ".ily", ".lyi")

# Parts of the system outside /usr that LilyPond, Ghostscript and fontconfig read.
_SYSTEM = (
    "/etc/fonts", "/etc/ghostscript", "/etc/ld.so.cache", "/etc/localtime",
    "/var/lib/ghostscript", "/var/cache/fontconfig",
)
_USER_FONTS = (
    ".fonts", ".fonts.conf", ".config/fontconfig", ".local/share/fonts",
    ".cache/fontconfig",
)
# Of a LilyPond that is installed outside /usr, such as an unpacked release.
_INSTALLATION = ("bin", "lib", "lib64", "libexec", "share/lilypond", "share/guile")

_NOT_FOUND = re.compile(
    r"cannot find file: `(?P<name>[^\n]+?)'\s*"
    r"\((?:search|load) path: `(?P<dirs>[^\n]*?)'"
)


def available() -> bool:
    return shutil.which("bwrap") is not None


def _is_shared(folder: Path) -> bool:
    """Whether a folder holds far more than one score's files.

    These are the home folder, the temporary folders and everything above them.
    /tmp and /run also hold sockets, and a read-only mount still allows
    connecting to a socket and so controlling the program that listens on it.
    """
    places = [Path.home(), Path("/tmp"), Path("/var/tmp"), Path("/run/user"),
              Path(tempfile.gettempdir()),
              Path(os.environ.get("XDG_RUNTIME_DIR", "/run/user"))]
    return any(place.resolve().is_relative_to(folder) for place in places)


def _inside(path: Path, folders: list[Path]) -> bool:
    return any(path.is_relative_to(folder) for folder in folders)


def _read_only(source: Path | str, target: Path | str | None = None) -> list[str]:
    return ["--ro-bind-try", str(source), str(target or source)]


def _folder(folder: str, mounted: list[Path]) -> list[str]:
    """Options that make a folder of scores readable."""
    real = Path(folder).resolve()
    # The path as written may lead through a symbolic link that does not exist
    # in the sandbox, so the folder appears under both names. A link inside a
    # mounted folder does exist there.
    targets = [real]
    written = Path(os.path.normpath(folder))
    if written != real and not _inside(written, mounted):
        targets.append(written)
    if not _is_shared(real):
        return [o for target in targets for o in _read_only(real, target)]
    try:
        files = [
            entry.name for entry in os.scandir(real)
            if entry.name.endswith(LILYPOND_SUFFIXES)
            and entry.is_file() and os.access(entry.path, os.R_OK)
        ]
    except OSError:
        return []
    return [o for target in targets for name in files
            for o in _read_only(real / name, target / name)]


def environment() -> dict[str, str]:
    """A fresh environment, since the session's one may hold credentials."""
    return {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "HOME": str(Path.home()),
        # Untranslated messages, so that they can be parsed.
        "LC_ALL": "C.UTF-8",
        "LANGUAGE": "C",
    }


def wrap(command: list[str], source: Path, output: Path,
         folders: list[str]) -> list[str]:
    """Return a command that runs LilyPond with access to these folders only.

    `source` and `folders` are readable; `output` is the one writable place
    that outlives the run.
    """
    program = Path(shutil.which(command[0]) or command[0]).resolve()
    options = [
        "--unshare-all",  # no network, and no view of other processes
        "--die-with-parent",
        "--ro-bind", "/usr", "/usr",
        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",
    ]
    for name in ("bin", "sbin", "lib", "lib64"):
        path = Path("/", name)
        if path.is_symlink():
            options += ["--symlink", os.readlink(path), str(path)]
        else:
            options += _read_only(path)
    for path in _SYSTEM:
        options += _read_only(path)
    for name in _USER_FONTS:
        options += _read_only(Path.home() / name)
    if not program.is_relative_to("/usr"):
        for name in _INSTALLATION:
            options += _read_only(program.parent.parent / name)

    # A mount hides what an earlier one put below it, and a mount point cannot
    # be created inside a read-only folder. So go from the outermost folder
    # inwards, and skip what is already visible.
    mounted: list[Path] = []
    for folder in sorted(folders, key=lambda f: len(Path(f).resolve().parts)):
        real = Path(folder).resolve()
        if _inside(real, mounted):
            continue
        options += _folder(folder, mounted)
        if not _is_shared(real):
            mounted.append(real)

    options += ["--ro-bind", str(source), str(source),
                "--bind", str(output), str(output),
                "--chdir", str(source)]
    # An absolute path, since the search would use environment()'s PATH.
    return [shutil.which("bwrap") or "bwrap", *options, "--", str(program), *command[1:]]


def blocked_folders(log: str, folders: list[str], scratch: Path) -> list[str]:
    """Folders of files that LilyPond missed only because of the sandbox.

    The log is under the control of the score, so this is a question to put to
    the user and not a reason to allow anything.
    """
    found = []
    for match in _NOT_FOUND.finditer(log):
        # LilyPond prints the folders it searched. A folder name containing a
        # colon is split wrongly there, hence also the known ones.
        for start in [*match["dirs"].split(":"), *folders]:
            if not start.startswith("/") or Path(start).is_relative_to(scratch):
                continue
            file = Path(start, match["name"])
            folder = os.path.normpath(file.parent)
            try:
                missed = file.is_file()
            except (OSError, ValueError):
                continue
            if missed and folder not in (*folders, *found):
                found.append(folder)
    return found
