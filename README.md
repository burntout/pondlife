# PondLife

A GNOME (GTK 4, libadwaita) editor for LilyPond files with a live score preview.

![The code of a melody beside its score. Two selected bars are highlighted in both.](docs/screenshots/editing.png)

The syntax help (F1) lists the major LilyPond syntax, with examples to copy. Ask it in your
own words:

![The question “How do I make it get louder?” in the syntax help, with the examples that
answer it.](docs/screenshots/syntax-help.png)

While you type, a list offers the keywords that can stand at the cursor. In `\paper`, for
example, it has no commands for music:

![The list of keywords that start with “ragged”, inside a paper block.](docs/screenshots/completion.png)

Find and replace (Ctrl+F, Ctrl+H) also shows each match in the score:

![A search for a note, with the match marked in the code and in the score.](docs/screenshots/find.png)

The page layout panel (Ctrl+Shift+P) turns the page, and sets the size and number of its
lines:

![The page layout panel beside a score on a landscape page, with four bars on each line.](docs/screenshots/page-layout.png)

The main menu (F10) opens, saves and prints files, and leads to the other commands:

![The main menu, open over a score, with Open, Save As and Print at the top.](docs/screenshots/main-menu.png)

## Install

Needs Debian 13 (trixie) or later: GTK 4.14 and libadwaita 1.5 are the minimum.

    sudo apt install ./pondlife_0.11.0_all.deb

`apt` also installs LilyPond, Bubblewrap and the GTK libraries. Start PondLife from the
application grid, or run `pondlife file.ly`.

To install it for one user only, install the packages listed under
[Run from source](#run-from-source), then run this from a copy of the repository:

    packaging/install-user.sh pondlife_0.11.0_all.deb

## Run from source

    sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 \
        gir1.2-gtksource-5 gir1.2-poppler-0.18 lilypond bubblewrap
    python3 -m pondlife file.ly

## Example

[examples/cant-help-lovin-dat-man.ly](examples/cant-help-lovin-dat-man.ly) is a lead sheet
with chord names, repeat endings and a coda. It needs no other files:

    pondlife examples/cant-help-lovin-dat-man.ly

## How it behaves

- The score is re-engraved half a second after the last edit, from a scratch copy
  of the text. Your file changes only when you save.
- While the text has an error, the last good score stays visible. Problems are
  listed below the editor; click one to go to its line.
- If another program changes the open file, PondLife reloads it, or asks first if
  you have unsaved edits.
- A list of keywords opens when you type a `\`, or the start of a name such as `title` in
  `\header`. It has only what LilyPond accepts in the block around the cursor, and your
  own variables from earlier in the file. Up and Down choose a keyword, Enter or Tab
  inserts it, and Escape closes the list. Once a whole keyword is typed the list closes,
  so that Enter starts a new line. Ctrl+Space opens the list at any time.
- The list does not know variables from included files, nor whether a keyword fits the
  exact spot: `\major` is offered anywhere in music, though it belongs after `\key`.
- Click a note or another symbol in the score to highlight its code. This
  also works while the score lags behind your edits. A symbol that
  comes from an included file is not highlighted; PondLife names the file instead.
  Stems and bar lines are not linked to code, and for unusual syntax the highlight
  can start in the right place but be too short or too long.
- With the keyboard, press Ctrl+Tab in the code to move to the score. Left and Right then
  move between symbols in the order of the code, Up and Down move to the symbol above
  or below, and Enter goes to the symbol's code. A screen reader reads out the code and
  line number of each symbol.
- Select code to highlight its symbols in the score, which scrolls to them if none is
  in view. A symbol counts even if only part of its code is selected, and music that is
  written once but played twice is highlighted in both places. To highlight the music
  of a variable, select the notes in its definition, not its name.
- The zoom buttons appear when you move the pointer over the score, or reach them with Tab.
- Relative `\include` paths resolve from the open file's folder. Press F5 after
  changing an included file.
- The print button, or Print in the main menu, prints the score, on A4 unless you choose another paper size in
  the print dialog. Pages keep their engraved size, and shrink only if the paper is
  too small. Recent edits are engraved first; if the text has an error, PondLife
  asks before it prints the score on screen.
- The page layout panel (Ctrl+Shift+P) turns the page to portrait or landscape, and sets
  the size of the staves and the number of lines on each page. LilyPond does not warn
  when the lines do not fit and overlap; reduce the staff size then. The panel changes
  the code itself, so the score looks the same in other programs, and Undo reverses it.
  It changes every place in the file that sets the same thing, but does not see settings
  in included files.
- Bars per line, in the same panel, adds a short program to the code, since LilyPond has
  no setting for it. While it is set, your `\break` commands stay in the code but have no
  effect; `\pageBreak` still works, and starts a new count. An upbeat does not count as a
  bar. A line runs on if a note or beam crosses the bar line where it would end. Too many
  bars run off the right edge, and LilyPond does not warn about it.
- Press F1 for a list of the major LilyPond syntax, with an example of each. The button
  beside an example copies it.
- Type in the help to search it in your own words, such as “getting louder” or “how do I
  start with an upbeat?”. The best answer is first. The search needs no network: it looks
  for the words of the question, and other words for the same thing, in the examples of the
  list. It cannot combine examples or find syntax that is not in the list. A question about
  several things lists an example of each. Code such as `\partial` can be searched too.

## Sandbox

LilyPond files can contain Scheme code, which runs as soon as a file is opened.
PondLife therefore runs LilyPond in a [Bubblewrap](https://github.com/containers/bubblewrap)
sandbox, and does not engrave at all if the sandbox is unavailable. In it, a score:

- has no network, and cannot see or signal other programs;
- can read the system's programs and fonts, your own fonts, and the folder of the
  open file with its subfolders, but no other files of yours;
- can write only to temporary folders that are deleted after each run.

If a score includes a file from another folder, PondLife asks before it makes that
folder and its subfolders readable. The permission covers only that window, and ends
when you close it or open another file in it.

If the open file is directly in your home folder or in `/tmp`, only the LilyPond
files (`.ly`, `.ily`, `.lyi`) directly in that folder are readable, not the rest.

The sandbox does not limit processor time, memory or temporary disk space, so a
malicious score can still slow the computer down. It also does not protect against
bugs in the Linux kernel, or in the PDF library that displays the result.

| Shortcut | Action |
| --- | --- |
| Ctrl+N, Ctrl+O | New window, open |
| Ctrl+S, Ctrl+Shift+S | Save, save as |
| Ctrl+Space | List the keywords that fit at the cursor |
| Ctrl+F, Ctrl+H | Find, find and replace |
| Ctrl+G, Ctrl+Shift+G | Next match, previous match |
| Ctrl+P | Print the score |
| Ctrl+Shift+P | Show or hide the page layout |
| F1 or F9 | Show or hide the syntax help |
| Ctrl+? | List all keyboard shortcuts |
| F5 or Ctrl+R | Refresh the score |
| Ctrl+plus, Ctrl+minus, Ctrl+0 | Zoom in, zoom out, fit width |

## Translate

The interface is in English, and can be translated. For German, for example:

    msginit -i po/pondlife.pot -o po/de.po -l de    # then fill in po/de.po
    echo de >> po/LINGUAS

`packaging/update-translations.sh` brings the messages up to date after a change to the
app. Messages from LilyPond itself stay in English.

## Develop

    python3 -m pytest             # needs python3-pytest
    packaging/build-deb.sh        # writes dist/; needs gettext once there are translations

The keywords for the completion are in `pondlife/data/keywords.json`. For a new version of
LilyPond, make the file again. This tries each keyword in each block, which takes a few
minutes:

    packaging/update-keywords.py

For each release, after changing the version, describe it in `data/*.metainfo.xml`, then
retake the screenshots. A test fails until this is done. To show a new feature, add a
scene to the script. It needs `xvfb` and `xauth`:

    xvfb-run -a -s "-screen 0 2600x1800x24" packaging/take-screenshots.py
