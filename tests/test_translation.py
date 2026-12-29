import symtable
from pathlib import Path

import pytest

PACKAGE = Path(__file__).parent.parent / "pondlife"


def scopes(table):
    yield table
    for child in table.get_children():
        yield from scopes(child)


@pytest.mark.parametrize("path", sorted(PACKAGE.glob("*.py")), ids=lambda p: p.name)
def test_no_function_uses_the_translation_function_as_a_spare_name(path):
    text = path.read_text()
    if "import _" not in text:
        return
    for scope in scopes(symtable.symtable(text, str(path), "exec")):
        if scope.get_type() == "function" and "_" in scope.get_identifiers():
            symbol = scope.lookup("_")
            # An unused *_ in a lambda hides nothing.
            assert not symbol.is_local() or not symbol.is_referenced(), scope.get_name()
            assert not (symbol.is_assigned() and not symbol.is_parameter()), (
                scope.get_name(), scope.get_lineno())
