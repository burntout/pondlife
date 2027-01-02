import pondlife.__main__  # noqa: F401  (selects the library versions)
from gi.repository import Gio
from pondlife.window import _main_menu


def actions(menu):
    for index in range(menu.get_n_items()):
        action = menu.get_item_attribute_value(index, Gio.MENU_ATTRIBUTE_ACTION)
        if action:
            yield action.get_string()
        section = menu.get_item_link(index, Gio.MENU_LINK_SECTION)
        if section:
            yield from actions(section)


def test_the_main_menu_opens_files():
    assert "win.open" in actions(_main_menu())


def test_the_main_menu_prints_the_score():
    assert "win.print" in actions(_main_menu())
