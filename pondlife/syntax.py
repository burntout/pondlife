"""The LilyPond syntax reference shown in the help sidebar.

The tests engrave every example, so each one must work as it stands: inside
\\relative c' { } if its section says in_music, or as a whole file otherwise.
"""

from typing import NamedTuple


class Entry(NamedTuple):
    meaning: str
    code: str


class Section(NamedTuple):
    title: str
    in_music: bool
    entries: list[Entry]


SECTIONS = [
    Section("Notes and Rests", True, [
        Entry("Notes", "c d e f g a b"),
        Entry("Sharp: add “is”. Flat: add “es”", "cis des fis bes"),
        Entry("Double sharp, double flat", "cisis beses"),
        Entry("Rest", "r4"),
        Entry("Rest for a whole bar", "R1"),
        Entry("Invisible rest", "s4"),
        Entry("An octave higher (') or lower (,)", "c' c,"),
        Entry("Relative octaves: each note is the closest one to the note before it",
              "\\relative c' { c e g c }"),
        Entry("Fixed octaves: every note is in the octave that starts at c'",
              "\\fixed c' { c e g c' }"),
        Entry("Always print an accidental, or print it in parentheses", "cis! cis?"),
        Entry("Print an octave lower, with an 8va line",
              "\\ottava #1 c'' d e f \\ottava #0"),
        Entry("Transpose from C up to D", "\\transpose c d { c' e' g' }"),
    ]),
    Section("Rhythm", True, [
        Entry("Whole, half, quarter, eighth, sixteenth", "c1 c2 c4 c8 c16"),
        Entry("A length applies until the next one", "c4 d e f"),
        Entry("Dotted note", "c4. d8"),
        Entry("Tie", "c2 ~ c4"),
        Entry("Triplet: three notes in the time of two", "\\tuplet 3/2 { c8 d e }"),
        Entry("Beam by hand", "c8[ d e f]"),
        Entry("Grace note", "\\grace d8 c4"),
        Entry("Grace note with a slash and a slur", "\\acciaccatura d8 c4"),
        Entry("Pickup: a first bar one quarter note long", "\\partial 4 g4 | c1"),
        Entry("Bar check: warns if the bar is not full", "c4 d e f |"),
    ]),
    Section("Clef, Key, Time and Tempo", True, [
        Entry("Clef: treble, alto, tenor or bass", "\\clef bass"),
        Entry("Key. Sharps and flats must still be written on the notes",
              "\\key g \\major fis4"),
        Entry("Minor key", "\\key a \\minor"),
        Entry("Time signature", "\\time 3/4"),
        Entry("Print 4/4 as numbers, not as C", "\\numericTimeSignature \\time 4/4"),
        Entry("Tempo", "\\tempo \"Allegro\" 4 = 120"),
    ]),
    Section("Chords and Voices", True, [
        Entry("Notes played together", "<c e g>2"),
        Entry("Repeat the last chord", "<c e g>4 q q q"),
        Entry("Rolled chord", "<c e g>2\\arpeggio"),
        Entry("Two voices on one staff", "<< { e4 f g2 } \\\\ { c,2 e } >>"),
    ]),
    Section("Expression", True, [
        Entry("Slur", "c4( d e f)"),
        Entry("Phrasing slur", "c4\\( d e f\\)"),
        Entry("Staccato, tenuto, accent, marcato", "c4-. d-- e-> f-^"),
        Entry("Fermata, trill, turn, mordent",
              "c4\\fermata d\\trill e\\turn f\\mordent"),
        Entry("Loudness, from \\ppp to \\fff", "c4\\p d\\mf e\\f f\\sfz"),
        Entry("Get louder until \\!", "c4\\< d e f\\!"),
        Entry("Get softer until the next dynamic", "c4\\> d e f\\p"),
        Entry("Text above (^) or below (_)", "c4^\"solo\" d_\"soft\""),
        Entry("Italic text", "c4_\\markup { \\italic dolce }"),
        Entry("Fingering", "c4-1 d-2 e-3"),
        Entry("Sustain pedal", "c4\\sustainOn d e f\\sustainOff"),
    ]),
    Section("Repeats and Bar Lines", True, [
        Entry("Repeat", "\\repeat volta 2 { c4 d e f }"),
        Entry("First and second endings",
              "\\repeat volta 2 { c4 d e f }\n"
              "\\alternative {\n  { g1 }\n  { c,1 }\n}"),
        Entry("Write the music out several times", "\\repeat unfold 4 { c8 d }"),
        Entry("Tremolo", "\\repeat tremolo 8 c16"),
        Entry("Double bar line", "c1 \\bar \"||\""),
        Entry("Final bar line", "c1 \\bar \"|.\""),
        Entry("Rehearsal mark: the next letter", "\\mark \\default c1"),
        Entry("Section name", "\\sectionLabel \"Chorus\" c1"),
        Entry("Start a new line, or a new page", "c1 \\break d1 \\pageBreak e1"),
    ]),
    Section("Appearance", True, [
        Entry("Stems up, down, automatic", "\\stemUp a4 \\stemDown a \\stemNeutral a"),
        Entry("Small notes, then normal size", "\\tiny c4 \\normalsize d"),
        Entry("Color one note", "\\once \\override NoteHead.color = #red c4"),
        Entry("Leave out the time signature", "\\omit Staff.TimeSignature"),
    ]),
    Section("Staves and Instruments", False, [
        Entry("One staff", "\\new Staff { c'4 d' e' f' }"),
        Entry("Piano",
              "\\new PianoStaff <<\n"
              "  \\new Staff { c''4 b' a' g' }\n"
              "  \\new Staff { \\clef bass c1 }\n"
              ">>"),
        Entry("Group of named instruments",
              "\\new StaffGroup <<\n"
              "  \\new Staff \\with { instrumentName = \"Flute\" }\n"
              "  { c''1 }\n"
              "  \\new Staff \\with { instrumentName = \"Cello\" }\n"
              "  { \\clef bass c1 }\n"
              ">>"),
        Entry("Guitar tablature", "\\new TabStaff { c4 e g c' }"),
        Entry("Drums: bass drum, snare, hi-hat", "\\drums { bd4 sn hh8 hh sn4 }"),
    ]),
    Section("Lyrics and Chord Names", False, [
        Entry("Lyrics: -- joins syllables, __ holds the last one",
              "{ c'4 d' e'( f') }\n\\addlyrics { Hel -- lo you __ }"),
        Entry("Chord names: C, A minor, G seventh, F major seventh",
              "\\chords { c1 a:m g:7 f:maj7 }"),
        Entry("Song with chord names, melody and lyrics",
              "<<\n"
              "  \\chords { c2 g:7 }\n"
              "  \\new Staff { e'4 e' d' d' }\n"
              "  \\addlyrics { Sing a lit -- tle }\n"
              ">>"),
    ]),
    Section("The File", False, [
        Entry("LilyPond version, on the first line", "\\version \"2.24.0\""),
        Entry("Comment: ignored by LilyPond", "% to the end of the line"),
        Entry("Comment over several lines", "%{\n  ignored\n%}"),
        Entry("Title and composer",
              "\\header {\n"
              "  title = \"My Tune\"\n"
              "  composer = \"A. Composer\"\n"
              "}"),
        Entry("Name some music, then use it. Names have letters only",
              "melody = { c'4 d' e' f' }\n\\new Staff { \\melody \\melody }"),
        Entry("Use another file", "\\include \"part.ily\""),
        Entry("English note names: s is sharp, f is flat",
              "\\include \"english.ly\"\n{ cs'4 bf' }"),
        Entry("Paper size", "\\paper { #(set-paper-size \"a4\") }"),
        Entry("Size of the music (normally 20)", "#(set-global-staff-size 24)"),
    ]),
]
