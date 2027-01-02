"""The LilyPond syntax reference shown in the help sidebar.

The tests engrave every example, so each one must work as it stands: inside
\\relative c' { } if its section says in_music, or as a whole file otherwise.
"""

from typing import NamedTuple

from .i18n import _


class Entry(NamedTuple):
    meaning: str
    code: str
    also: str  # other words and phrases that people use for it, for the search


class Section(NamedTuple):
    title: str
    in_music: bool
    entries: list[Entry]


SECTIONS = [
    Section(_("Notes and Rests"), True, [
        Entry(_("Notes"), "c d e f g a b",
              # Translators: this text and the others like it are not shown. Each lists,
              # between commas, other words and phrases that a musician might search for.
              # Use those of your language, as many as you like.
              _("pitch, pitches, letter names, melody, tune, scale, A to G")),
        Entry(_("Sharp: add “is”. Flat: add “es”"), "cis des fis bes",
              _("accidental, semitone, black key, C sharp, F sharp, B flat, E flat")),
        Entry(_("Double sharp, double flat"), "cisis beses",
              _("accidental")),
        Entry(_("Rest"), "r4",
              _("silence, pause between notes, crotchet rest, quarter rest, "
                "quaver rest, minim rest, gap, don't play")),
        Entry(_("Rest for a whole bar"), "R1",
              _("whole measure rest, full bar rest, empty bar, silent bar, "
                "semibreve rest, bars of rest, multi-measure rest, tacet")),
        Entry(_("Invisible rest"), "s4",
              _("hidden rest, spacer, skip, blank space, empty space")),
        Entry(_("An octave higher (') or lower (,)"), "c' c,",
              _("octave up, octave down, apostrophe, comma, upper, lower, raise, "
                "high note, low note, middle C")),
        Entry(_("Relative octaves: each note is the closest one to the note before it"),
              "\\relative c' { c e g c }",
              _("octave mode, closest note, leave out octave marks, jump, leap")),
        Entry(_("Fixed octaves: every note is in the octave that starts at c'"),
              "\\fixed c' { c e g c' }",
              _("absolute octaves, absolute pitch, octave mode")),
        Entry(_("Always print an accidental, or print it in parentheses"), "cis! cis?",
              _("courtesy accidental, cautionary accidental, reminder accidental, "
                "natural sign, brackets, force")),
        Entry(_("Print an octave lower, with an 8va line"),
              "\\ottava #1 c'' d e f \\ottava #0",
              _("8va, 8vb, 15ma, ottava, octave sign, octave bracket, ledger lines, "
                "too high to read")),
        Entry(_("Transpose from C up to D"), "\\transpose c d { c' e' g' }",
              _("transposing instrument, change key, different key, move up, "
                "move down, concert pitch, saxophone, alto sax, tenor sax, clarinet, "
                "trumpet, shift, interval")),
    ]),
    Section(_("Rhythm"), True, [
        Entry(_("Whole, half, quarter, eighth, sixteenth"), "c1 c2 c4 c8 c16",
              _("note lengths, note values, duration, how long, longer, shorter, "
                "semibreve, minim, crotchet, quaver, semiquaver, run of quavers, "
                "8th, 16th")),
        Entry(_("A length applies until the next one"), "c4 d e f",
              _("same length, same duration, repeat the duration, leave out the number")),
        Entry(_("Dotted note"), "c4. d8",
              _("dot after a note, dotted crotchet, dotted quarter, dotted minim, "
                "dotted half, dotted quaver, dotted rhythm, "
                "one and a half times as long")),
        Entry(_("Tie"), "c2 ~ c4",
              _("tied, tying, join two notes of the same pitch, "
                "hold over the bar line, sustain, longer note, connect")),
        Entry(_("Triplet: three notes in the time of two"), "\\tuplet 3/2 { c8 d e }",
              _("three in the space of two, tuplet, duplet, quintuplet, sextuplet, "
                "quaver triplet, crotchet triplet, three against two, "
                "irregular rhythm")),
        Entry(_("Beam by hand"), "c8[ d e f]",
              _("beaming, join quavers, join eighth notes, group quavers, "
                "connect the tails, flags")),
        Entry(_("Grace note"), "\\grace d8 c4",
              _("ornament, appoggiatura, small note before, decoration, quick note")),
        Entry(_("Grace note with a slash and a slur"), "\\acciaccatura d8 c4",
              _("ornament, acciaccatura, crushed note, crush, small note before, "
                "decoration, quick note")),
        Entry(_("Pickup: a first bar one quarter note long"), "\\partial 4 g4 | c1",
              _("upbeat, anacrusis, incomplete bar, partial bar, partial measure, "
                "short first bar, lead-in, start before the first bar")),
        Entry(_("Bar check: warns if the bar is not full"), "c4 d e f |",
              _("measure check, check the length of a bar, too many beats, "
                "count the beats, wrong length, pipe, vertical line")),
    ]),
    Section(_("Clef, Key, Time and Tempo"), True, [
        Entry(_("Clef: treble, alto, tenor or bass"), "\\clef bass",
              _("treble clef, bass clef, alto clef, tenor clef, G clef, F clef, "
                "C clef, left hand, viola, cello")),
        Entry(_("Key. Sharps and flats must still be written on the notes"),
              "\\key g \\major fis4",
              _("key signature, change key, major key, scale, in G major, F major, "
                "D major, how many sharps, how many flats")),
        Entry(_("Minor key"), "\\key a \\minor",
              _("key signature, minor scale, in A minor, F minor, D minor, sad key, "
                "mode, dorian")),
        Entry(_("Time signature"), "\\time 3/4",
              _("metre, meter, beats in a bar, beats per measure, waltz, "
                "change time, 2/4, 3/4, 4/4, 6/8, 12/8, 5/4, 7/8")),
        Entry(_("Print 4/4 as numbers, not as C"), "\\numericTimeSignature \\time 4/4",
              _("common time, cut time, C symbol, numeric time signature")),
        Entry(_("Tempo"), "\\tempo \"Allegro\" 4 = 120",
              _("speed, metronome mark, beats per minute, bpm, how fast, faster, "
                "slower, slow, quick, allegro, andante, swing")),
    ]),
    Section(_("Chords and Voices"), True, [
        Entry(_("Notes played together"), "<c e g>2",
              _("chord, chords, stack, several notes at once, at the same time, "
                "simultaneous, double stop, triad, harmony")),
        Entry(_("Repeat the last chord"), "<c e g>4 q q q",
              _("same chord again, repeated chords")),
        Entry(_("Rolled chord"), "<c e g>2\\arpeggio",
              _("arpeggio, arpeggiated, spread chord, broken chord, roll, strum, "
                "wavy line")),
        Entry(_("Two voices on one staff"), "<< { e4 f g2 } \\\\ { c,2 e } >>",
              _("parts, polyphony, counterpoint, independent rhythms, two melodies, "
                "stems in opposite directions, melody and accompaniment, together, "
                "different rhythms at the same time, guitar bass line")),
    ]),
    Section(_("Expression"), True, [
        Entry(_("Slur"), "c4( d e f)",
              _("slurred, legato, smooth, smoothly, curved line, curve, "
                "joined notes, connect notes, bowing, one bow, one breath")),
        Entry(_("Phrasing slur"), "c4\\( d e f\\)",
              _("phrase mark, phrase, long curved line, curve over a phrase, "
                "slur over slurs, legato")),
        Entry(_("Staccato, tenuto, accent, marcato"), "c4-. d-- e-> f-^",
              _("articulation, short notes, detached, dot over a note, dot above, "
                "dot under a note, line over a note, emphasis, emphasise, emphasize, "
                "stress, hit hard, wedge")),
        Entry(_("Fermata, trill, turn, mordent"),
              "c4\\fermata d\\trill e\\turn f\\mordent",
              _("pause, hold, hold a note, bird's eye, ornament, ornaments, "
                "decoration, shake, squiggle, symbol above a note")),
        Entry(_("Loudness, from \\ppp to \\fff"), "c4\\p d\\mf e\\f f\\sfz",
              _("dynamics, dynamic, volume, loud, soft, quiet, quietly, piano, "
                "pianissimo, forte, fortissimo, mezzo, mezzo forte, mezzo piano, "
                "sforzando, pp, mp, mf, ff")),
        Entry(_("Get louder until \\!"), "c4\\< d e f\\!",
              _("louder, crescendo, cresc, hairpin, swell, grow, increase volume, "
                "build up, gradually louder, opening wedge")),
        Entry(_("Get softer until the next dynamic"), "c4\\> d e f\\p",
              _("diminuendo, decrescendo, dim, decresc, hairpin, quieter, fade, "
                "fade out, decrease volume, die away, gradually softer, closing wedge")),
        Entry(_("Text above (^) or below (_)"), "c4^\"solo\" d_\"soft\"",
              _("words above a note, write text, instruction, annotation, label, "
                "expression mark, direction, pizz, arco, rit, ritardando, slow down")),
        Entry(_("Italic text"), "c4_\\markup { \\italic dolce }",
              _("slanted, style, font, format text, bold, expression mark, dolce")),
        Entry(_("Fingering"), "c4-1 d-2 e-3",
              _("finger numbers, fingers, which finger")),
        Entry(_("Sustain pedal"), "c4\\sustainOn d e f\\sustainOff",
              _("piano pedal, ped, pedalling, damper, hold the pedal")),
    ]),
    Section(_("Repeats and Bar Lines"), True, [
        Entry(_("Repeat"), "\\repeat volta 2 { c4 d e f }",
              _("repeat sign, repeat marks, play again, play twice, again, loop, "
                "repeat a section, two dots")),
        Entry(_("First and second endings"),
              "\\repeat volta 2 { c4 d e f }\n"
              "\\alternative {\n  { g1 }\n  { c,1 }\n}",
              _("first time bar, second time bar, 1st ending, 2nd ending, "
                "alternative ending, different ending, volta bracket, volta")),
        Entry(_("Write the music out several times"), "\\repeat unfold 4 { c8 d }",
              _("copy, duplicate, unfold, same notes again, repeated pattern, "
                "ostinato, without repeat signs")),
        Entry(_("Tremolo"), "\\repeat tremolo 8 c16",
              _("fast repeated notes, shake, slashes on the stem, rapid repetition")),
        Entry(_("Double bar line"), "c1 \\bar \"||\"",
              _("thin double line, end of a section, two lines")),
        Entry(_("Final bar line"), "c1 \\bar \"|.\"",
              _("end of the piece, end bar, finish, last bar, thick line, ending, "
                "the end")),
        Entry(_("Rehearsal mark: the next letter"), "\\mark \\default c1",
              _("rehearsal letter, letter in a box, letter A, section letter, marker")),
        Entry(_("Section name"), "\\sectionLabel \"Chorus\" c1",
              _("section label, verse, chorus, bridge, intro, heading, "
                "name a section, part of a song")),
        Entry(_("Start a new line, or a new page"), "c1 \\break d1 \\pageBreak e1",
              _("line break, page break, break, new system, next line, next page, "
                "split, wrap")),
    ]),
    Section(_("Appearance"), True, [
        Entry(_("Stems up, down, automatic"), "\\stemUp a4 \\stemDown a \\stemNeutral a",
              _("stem direction, flip the stem, tails, sticks, upside down")),
        Entry(_("Small notes, then normal size"), "\\tiny c4 \\normalsize d",
              _("cue notes, tiny, size of notes, smaller, bigger, larger")),
        Entry(_("Color one note"), "\\once \\override NoteHead.color = #red c4",
              _("colour, coloured, red, blue, highlight a note, change the look")),
        Entry(_("Leave out the time signature"), "\\omit Staff.TimeSignature",
              _("hide, remove, no time signature, without a time signature, "
                "invisible, free time")),
    ]),
    Section(_("Staves and Instruments"), False, [
        Entry(_("One staff"), "\\new Staff { c'4 d' e' f' }",
              _("stave, single line of music, five lines, melody line, solo, new staff")),
        Entry(_("Piano"),
              "\\new PianoStaff <<\n"
              "  \\new Staff { c''4 b' a' g' }\n"
              "  \\new Staff { \\clef bass c1 }\n"
              ">>",
              _("grand staff, two staves, two hands, left hand, right hand, "
                "keyboard, treble and bass together, brace")),
        Entry(_("Group of named instruments"),
              "\\new StaffGroup <<\n"
              "  \\new Staff \\with { instrumentName = \"Flute\" }\n"
              "  { c''1 }\n"
              "  \\new Staff \\with { instrumentName = \"Cello\" }\n"
              "  { \\clef bass c1 }\n"
              ">>",
              _("ensemble, band, orchestra, quartet, duet, trio, "
                "score for several instruments, instrument name, "
                "name of the instrument, label a staff, violin, flute, cello, "
                "saxophone, several staves, bracket")),
        Entry(_("Guitar tablature"), "\\new TabStaff { c4 e g c' }",
              _("tab, tabs, tablature, fret, frets, strings, bass guitar")),
        Entry(_("Drums: bass drum, snare, hi-hat"), "\\drums { bd4 sn hh8 hh sn4 }",
              _("percussion, drum kit, drum set, cymbal, drum beat, groove")),
    ]),
    Section(_("Lyrics and Chord Names"), False, [
        Entry(_("Lyrics: -- joins syllables, __ holds the last one"),
              "{ c'4 d' e'( f') }\n\\addlyrics { Hel -- lo you __ }",
              _("words, song words, singing, vocals, voice, syllable, "
                "text under the notes, hyphen, melisma")),
        Entry(_("Chord names: C, A minor, G seventh, F major seventh"),
              "\\chords { c1 a:m g:7 f:maj7 }",
              _("chord symbols, chords above the staff, letters above the music, "
                "guitar chords, jazz chords, chord changes, lead sheet, minor chord, "
                "seventh chord, Am, G7, Cmaj7")),
        Entry(_("Song with chord names, melody and lyrics"),
              "<<\n"
              "  \\chords { c2 g:7 }\n"
              "  \\new Staff { e'4 e' d' d' }\n"
              "  \\addlyrics { Sing a lit -- tle }\n"
              ">>",
              _("lead sheet, fake book, songbook, vocal, words and chords, "
                "whole song, complete example")),
    ]),
    Section(_("The File"), False, [
        Entry(_("LilyPond version, on the first line"), "\\version \"2.24.0\"",
              _("version number, first line, compatibility, warning about the version")),
        Entry(_("Comment: ignored by LilyPond"), "% to the end of the line",
              _("note to myself, remark, disable a line, hide code, turn off, "
                "private note")),
        Entry(_("Comment over several lines"), "%{\n  ignored\n%}",
              _("block comment, remark, disable several lines, hide code, turn off")),
        Entry(_("Title and composer"),
              "\\header {\n"
              "  title = \"My Tune\"\n"
              "  composer = \"A. Composer\"\n"
              "}",
              _("name of the piece, heading, author, subtitle, arranger, "
                "top of the page, who wrote it, header")),
        Entry(_("Name some music, then use it. Names have letters only"),
              "melody = { c'4 d' e' f' }\n\\new Staff { \\melody \\melody }",
              _("variable, reuse, define, store, use the same music twice, organise, "
                "organize, split into parts")),
        Entry(_("Use another file"), "\\include \"part.ily\"",
              _("include, import, separate file, several files, split the file")),
        Entry(_("English note names: s is sharp, f is flat"),
              "\\include \"english.ly\"\n{ cs'4 bf' }",
              _("language, american names, sharp and flat spelling, fs, bf, eb")),
        Entry(_("Paper size"), "\\paper { #(set-paper-size \"a4\") }",
              _("A4, letter, page size, page format, landscape, portrait, orientation")),
        Entry(_("Size of the music (normally 20)"), "#(set-global-staff-size 24)",
              _("staff size, bigger, smaller, larger, scale, zoom, enlarge, shrink, "
                "font size, easier to read, large print")),
    ]),
]
