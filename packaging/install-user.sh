#!/bin/sh
# Installs a PondLife package for the current user only, in ~/.local.
#     packaging/install-user.sh pondlife_<version>_all.deb
# LilyPond, Bubblewrap and the GTK libraries must be installed already.
set -eu
[ $# = 1 ] || { sed -n 's/^# //p' "$0" >&2; exit 2; }
id=io.github.burntout.PondLife
share=$HOME/.local/share
bin=$HOME/.local/bin
files=$(mktemp -d)
trap 'rm -rf "$files"' EXIT
dpkg-deb -x "$1" "$files"

mkdir -p "$bin" "$share"
rm -rf "$share/pondlife"  # modules that a newer version no longer has
cp -r "$files/usr/share/." "$share/"
# These name the program by its full path.
sed "s|/usr/share/pondlife|$share/pondlife|" "$files/usr/bin/pondlife" > "$bin/pondlife"
chmod 755 "$bin/pondlife"
sed -i "s|^Exec=pondlife|Exec=$bin/pondlife|" "$share/applications/$id.desktop"
sed -i "s|^Exec=/usr/bin/pondlife|Exec=$bin/pondlife|" "$share/dbus-1/services/$id.service"
echo "Installed in $HOME/.local"
