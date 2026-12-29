from pathlib import Path

from pondlife import __version__

FOLDER = Path(__file__).parent.parent / "docs" / "screenshots"


def test_screenshots_show_this_version():
    taken = (FOLDER / "VERSION").read_text().strip()
    assert taken == __version__, "run packaging/take-screenshots.py"
