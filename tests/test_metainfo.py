from pathlib import Path
from xml.etree import ElementTree

from pondlife import APP_ID, __version__

DATA = Path(__file__).parent.parent / "data"


def test_software_centres_are_told_about_this_version():
    root = ElementTree.parse(DATA / f"{APP_ID}.metainfo.xml").getroot()
    assert root.findtext("id") == APP_ID
    assert root.find("releases/release").get("version") == __version__
