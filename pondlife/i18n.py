"""Translations of the interface. Import _ and ngettext to mark a message."""

import gettext
from pathlib import Path

DOMAIN = "pondlife"
# The package goes in share/pondlife/pondlife, beside share/locale. This holds for
# /usr and for ~/.local.
_LOCALE = Path(__file__).resolve().parents[2] / "locale"
_translation = gettext.translation(DOMAIN, _LOCALE, fallback=True)

_ = _translation.gettext
ngettext = _translation.ngettext
