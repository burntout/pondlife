\version "2.24.0"

% A lead sheet: melody, chord names, first and second endings, and a coda.
% To transpose everything, change the second "c" in "\transpose c c" at the end.

\header {
  title = "Can’t Help Lovin’ Dat Man"
  composer = "Jerome Kern"
  tagline = ##f
}

harmonies = \chordmode {
  % A
  c2:maj7 a2:m7 | d2:m7 g2:7.5+ | c2:maj7 g4:m7 c4:7.9- |
  f2:6 bes2:7 | e2:m7 a2:m7 | aes2:7 g2:7.5+ |
  c2:6 cis2:dim7 | d2:m7 g2:7.5+ |   % first ending
  c2:6 cis2:dim7 | g2:m7 c2:7.9- |   % second ending
  % B
  f1:6 | c1:dim7 | c1:maj7 | ees1:dim7 |
  c1:maj7 | d1:7 | d1:m7 | g1:7.5+ |
  % Coda
  aes2 g2:7.5+ | c2:6 ees2:9 | d2:9 g2:7.5+ |
}

section =
#(define-music-function (label) (markup?)
   #{ \mark \markup \box #label #})

% Text below the staff that ends at the bar line, such as "D.C. al Coda"
jump =
#(define-music-function (text) (markup?)
   #{ \tweak direction #DOWN \textEndMark #text #})

melody = {
  \key c \major
  \time 4/4
  \section "A"
  \repeat volta 2 {
    g'8 g' g' c''~ c''4 c'' | c''8 g' g' g'~ g'2 | e'8 e' e' a'~ a'4 a' | \break
    a'8 d' d' d'~ d'2 | g'2 c' | \jump "To Coda"
    aes8 c' c' ees'~ ees'4 d' | \break
  } \alternative {
    { c'2~ c'~ | c'2 r | }
    { c'1~ | c'2. r4 | }
  }
  \bar "||" \break
  \section "B"
  d'4 d' d' d'8 ees'~ | ees'1 | e'4 e' e' e'8 fis'~ | fis'1 | \break
  g'4 g' g' g' | a'4 a' a' a' | d''2~ d''8 c'' b' a' | g'1 | \jump "D.C. al Coda"
  \bar "||" \break
  \section "Coda"
  ees''8 c'' d'' ees''~ ees''4 d'' | c''1~ | c''2. r4 | \bar "|."
}

\score {
  \transpose c c <<
    \new ChordNames \with { minorChordModifier = \markup "-" } \harmonies
    \new Staff \melody
  >>
  \layout {
    indent = 0
    \context {
      \Score
      \override RehearsalMark.self-alignment-X = #LEFT
      \override RehearsalMark.font-size = #0
    }
  }
}
