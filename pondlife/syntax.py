"""The LilyPond syntax reference shown in the help sidebar.

The tests engrave every example, so each one must work as it stands: inside
\\relative c' { } if its section says in_music, or as a whole file otherwise.
"""

from typing import NamedTuple

from .i18n import _


class Entry(NamedTuple):
    meaning: str
    code: str


class Section(NamedTuple):
    title: str
    in_music: bool
    entries: list[Entry]


SECTIONS = [
    Section(_("Notes and Rests"), True, [
        Entry(_("Notes"), "c d e f g a b"),
        Entry(_("Sharp: add “is”. Flat: add “es”"), "cis des fis bes"),
        Entry(_("Double sharp, double flat"), "cisis beses"),
        Entry(_("Rest"), "r4"),
        Entry(_("Rest for a whole bar"), "R1"),
        Entry(_("Invisible rest"), "s4"),
        Entry(_("An octave higher (') or lower (,)"), "c' c,"),
        Entry(_("Relative octaves: each note is the closest one to the note before it"),
              "\\relative c' { c e g c }"),
        Entry(_("Fixed octaves: every note is in the octave that starts at c'"),
              "\\fixed c' { c e g c' }"),
        Entry(_("Always print an accidental, or print it in parentheses"), "cis! cis?"),
        Entry(_("Print an octave lower, with an 8va line"),
              "\\ottava #1 c'' d e f \\ottava #0"),
        Entry(_("Transpose from C up to D"), "\\transpose c d { c' e' g' }"),
    ]),
    Section(_("Rhythm"), True, [
        Entry(_("Whole, half, quarter, eighth, sixteenth"), "c1 c2 c4 c8 c16"),
        Entry(_("A length applies until the next one"), "c4 d e f"),
        Entry(_("Dotted note"), "c4. d8"),
        Entry(_("Tie"), "c2 ~ c4"),
        Entry(_("Triplet: three notes in the time of two"), "\\tuplet 3/2 { c8 d e }"),
        Entry(_("Beam by hand"), "c8[ d e f]"),
        Entry(_("Grace note"), "\\grace d8 c4"),
        Entry(_("Grace note with a slash and a slur"), "\\acciaccatura d8 c4"),
        Entry(_("Pickup: a first bar one quarter note long"), "\\partial 4 g4 | c1"),
        Entry(_("Bar check: warns if the bar is not full"), "c4 d e f |"),
    ]),
    Section(_("Clef, Key, Time and Tempo"), True, [
        Entry(_("Clef: treble, alto, tenor or bass"), "\\clef bass"),
        Entry(_("Key. Sharps and flats must still be written on the notes"),
              "\\key g \\major fis4"),
        Entry(_("Minor key"), "\\key a \\minor"),
        Entry(_("Time signature"), "\\time 3/4"),
        Entry(_("Print 4/4 as numbers, not as C"), "\\numericTimeSignature \\time 4/4"),
        Entry(_("Tempo"), "\\tempo \"Allegro\" 4 = 120"),
    ]),
    Section(_("Chords and Voices"), True, [
        Entry(_("Notes played together"), "<c e g>2"),
        Entry(_("Repeat the last chord"), "<c e g>4 q q q"),
        Entry(_("Rolled chord"), "<c e g>2\\arpeggio"),
        Entry(_("Two voices on one staff"), "<< { e4 f g2 } \\\\ { c,2 e } >>"),
    ]),
    Section(_("Expression"), True, [
        Entry(_("Slur"), "c4( d e f)"),
        Entry(_("Phrasing slur"), "c4\\( d e f\\)"),
        Entry(_("Staccato, tenuto, accent, marcato"), "c4-. d-- e-> f-^"),
        Entry(_("Fermata, trill, turn, mordent"),
              "c4\\fermata d\\trill e\\turn f\\mordent"),
        Entry(_("Loudness, from \\ppp to \\fff"), "c4\\p d\\mf e\\f f\\sfz"),
        Entry(_("Get louder until \\!"), "c4\\< d e f\\!"),
        Entry(_("Get softer until the next dynamic"), "c4\\> d e f\\p"),
        Entry(_("Text above (^) or below (_)"), "c4^\"solo\" d_\"soft\""),
        Entry(_("Italic text"), "c4_\\markup { \\italic dolce }"),
        Entry(_("Fingering"), "c4-1 d-2 e-3"),
        Entry(_("Sustain pedal"), "c4\\sustainOn d e f\\sustainOff"),
    ]),
    Section(_("Repeats and Bar Lines"), True, [
        Entry(_("Repeat"), "\\repeat volta 2 { c4 d e f }"),
        Entry(_("First and second endings"),
              "\\repeat volta 2 { c4 d e f }\n"
              "\\alternative {\n  { g1 }\n  { c,1 }\n}"),
        Entry(_("Write the music out several times"), "\\repeat unfold 4 { c8 d }"),
        Entry(_("Tremolo"), "\\repeat tremolo 8 c16"),
        Entry(_("Double bar line"), "c1 \\bar \"||\""),
        Entry(_("Final bar line"), "c1 \\bar \"|.\""),
        Entry(_("Rehearsal mark: the next letter"), "\\mark \\default c1"),
        Entry(_("Section name"), "\\sectionLabel \"Chorus\" c1"),
        Entry(_("Start a new line, or a new page"), "c1 \\break d1 \\pageBreak e1"),
    ]),
    Section(_("Appearance"), True, [
        Entry(_("Stems up, down, automatic"), "\\stemUp a4 \\stemDown a \\stemNeutral a"),
        Entry(_("Small notes, then normal size"), "\\tiny c4 \\normalsize d"),
        Entry(_("Color one note"), "\\once \\override NoteHead.color = #red c4"),
        Entry(_("Leave out the time signature"), "\\omit Staff.TimeSignature"),
    ]),
    Section(_("Staves and Instruments"), False, [
        Entry(_("One staff"), "\\new Staff { c'4 d' e' f' }"),
        Entry(_("Piano"),
              "\\new PianoStaff <<\n"
              "  \\new Staff { c''4 b' a' g' }\n"
              "  \\new Staff { \\clef bass c1 }\n"
              ">>"),
        Entry(_("Group of named instruments"),
              "\\new StaffGroup <<\n"
              "  \\new Staff \\with { instrumentName = \"Flute\" }\n"
              "  { c''1 }\n"
              "  \\new Staff \\with { instrumentName = \"Cello\" }\n"
              "  { \\clef bass c1 }\n"
              ">>"),
        Entry(_("Guitar tablature"), "\\new TabStaff { c4 e g c' }"),
        Entry(_("Drums: bass drum, snare, hi-hat"), "\\drums { bd4 sn hh8 hh sn4 }"),
    ]),
    Section(_("Lyrics and Chord Names"), False, [
        Entry(_("Lyrics: -- joins syllables, __ holds the last one"),
              "{ c'4 d' e'( f') }\n\\addlyrics { Hel -- lo you __ }"),
        Entry(_("Chord names: C, A minor, G seventh, F major seventh"),
              "\\chords { c1 a:m g:7 f:maj7 }"),
        Entry(_("Song with chord names, melody and lyrics"),
              "<<\n"
              "  \\chords { c2 g:7 }\n"
              "  \\new Staff { e'4 e' d' d' }\n"
              "  \\addlyrics { Sing a lit -- tle }\n"
              ">>"),
    ]),
    Section(_("The File"), False, [
        Entry(_("LilyPond version, on the first line"), "\\version \"2.24.0\""),
        Entry(_("Comment: ignored by LilyPond"), "% to the end of the line"),
        Entry(_("Comment over several lines"), "%{\n  ignored\n%}"),
        Entry(_("Title and composer"),
              "\\header {\n"
              "  title = \"My Tune\"\n"
              "  composer = \"A. Composer\"\n"
              "}"),
        Entry(_("Name some music, then use it. Names have letters only"),
              "melody = { c'4 d' e' f' }\n\\new Staff { \\melody \\melody }"),
        Entry(_("Use another file"), "\\include \"part.ily\""),
        Entry(_("English note names: s is sharp, f is flat"),
              "\\include \"english.ly\"\n{ cs'4 bf' }"),
        Entry(_("Paper size"), "\\paper { #(set-paper-size \"a4\") }"),
        Entry(_("Size of the music (normally 20)"), "#(set-global-staff-size 24)"),
    ]),
]
