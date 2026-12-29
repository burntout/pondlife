# PondLife

A GNOME (GTK 4, libadwaita) editor for LilyPond files with a live score preview.

## Install

Needs Debian 13 (trixie) or later: GTK 4.12 and libadwaita 1.5 are the minimum.

    sudo apt install ./pondlife_0.1.0_all.deb

`apt` also installs LilyPond and the GTK libraries. Start PondLife from the
application grid, or run `pondlife file.ly`.

## Run from source

    sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 \
        gir1.2-gtksource-5 gir1.2-poppler-0.18 lilypond
    python3 -m pondlife file.ly

## How it behaves

- The score is re-engraved half a second after the last edit, from a scratch copy
  of the text. Your file changes only when you save.
- While the text has an error, the last good score stays visible. Problems are
  listed below the editor; click one to go to its line.
- If another program changes the open file, PondLife reloads it, or asks first if
  you have unsaved edits.
- Relative `\include` paths resolve from the open file's folder. Press F5 after
  changing an included file.
- Press F1 for a list of the major LilyPond syntax, with an example of each,
  and type to search it. The button beside an example copies it.

**Opening a file runs it.** LilyPond files can contain Scheme code that has full
access to your account, and LilyPond 2.24 has no safe mode. Do not open files from
sources you do not trust.

| Shortcut | Action |
| --- | --- |
| Ctrl+N, Ctrl+O | New window, open |
| Ctrl+S, Ctrl+Shift+S | Save, save as |
| F1 | Show or hide the syntax help |
| F5 | Refresh the score |
| Ctrl+plus, Ctrl+minus, Ctrl+0 | Zoom in, zoom out, fit width |

## Develop

    python3 -m pytest             # needs python3-pytest
    packaging/build-deb.sh        # writes dist/
