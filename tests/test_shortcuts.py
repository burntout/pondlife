import pondlife.__main__  # noqa: F401  (selects the library versions)
from pondlife.app import ACCELS
from pondlife.shortcuts import GROUPS


def test_every_shortcut_is_listed():
    listed = {key for _, shortcuts in GROUPS for _, keys in shortcuts
              for key in keys.split()}
    # The others are alternatives for keyboards on which plus needs Shift, say.
    assert {keys[0] for keys in ACCELS.values()} <= listed
