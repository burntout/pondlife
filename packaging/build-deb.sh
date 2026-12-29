#!/bin/sh
# Builds dist/pondlife_<version>_all.deb. Needs only dpkg-deb.
set -eu
cd "$(dirname "$0")/.."
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' pondlife/__init__.py)
id=io.github.burntout.PondLife
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
chmod 755 "$root"

install -d "$root/DEBIAN" "$root/usr/share/pondlife/pondlife/data"
install -m644 pondlife/*.py "$root/usr/share/pondlife/pondlife"
install -m644 pondlife/data/* "$root/usr/share/pondlife/pondlife/data"
install -Dm755 packaging/pondlife "$root/usr/bin/pondlife"
install -Dm644 "data/$id.desktop" "$root/usr/share/applications/$id.desktop"
install -Dm644 "data/$id.service" "$root/usr/share/dbus-1/services/$id.service"
install -Dm644 "data/$id.metainfo.xml" "$root/usr/share/metainfo/$id.metainfo.xml"
install -Dm644 "data/$id.svg" "$root/usr/share/icons/hicolor/scalable/apps/$id.svg"
install -Dm644 "data/$id-symbolic.svg" "$root/usr/share/icons/hicolor/symbolic/apps/$id-symbolic.svg"
cat > "$root/DEBIAN/control" <<END
Package: pondlife
Version: $version
Architecture: all
Section: sound
Priority: optional
Maintainer: burntout <burntout@users.noreply.github.com>
Depends: python3 (>= 3.11), python3-gi, python3-gi-cairo, gir1.2-gtk-4.0 (>= 4.14), gir1.2-adw-1 (>= 1.5), gir1.2-gtksource-5, gir1.2-poppler-0.18, lilypond, bubblewrap
Description: LilyPond editor with a live score preview
 Edits LilyPond files beside the engraved score, which is refreshed
 whenever the text changes.
END
mkdir -p dist
dpkg-deb --root-owner-group --build "$root" "dist/pondlife_${version}_all.deb"
