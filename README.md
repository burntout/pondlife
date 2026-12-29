# PondLife

A GNOME (GTK 4, libadwaita) editor for LilyPond files.

## Run from source

Needs Debian 13 (trixie) or later: GTK 4.12 and libadwaita 1.5 are the minimum.

    sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 \
        gir1.2-gtksource-5
    python3 -m pondlife file.ly

| Shortcut | Action |
| --- | --- |
| Ctrl+N, Ctrl+O | New window, open |
| Ctrl+S, Ctrl+Shift+S | Save, save as |
