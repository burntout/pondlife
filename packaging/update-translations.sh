#!/bin/sh
# Collects the messages of the app in po/pondlife.pot, and updates each translation.
# Needs gettext and appstream.
set -eu
cd "$(dirname "$0")/.."
id=io.github.burntout.PondLife
# Without dates, the file changes only when a message does.
xgettext --from-code=UTF-8 --add-comments=Translators --package-name=pondlife \
    --add-location=file -o - pondlife/*.py "data/$id.desktop" "data/$id.metainfo.xml" |
    sed '/^"POT-Creation-Date:/d; s/charset=CHARSET/charset=UTF-8/' > po/pondlife.pot
while read -r language; do
    msgmerge --quiet --update --backup=none "po/$language.po" po/pondlife.pot
done < po/LINGUAS
