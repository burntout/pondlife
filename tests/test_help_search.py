import pytest

from pondlife.help_search import HelpSearch
from pondlife.syntax import SECTIONS


@pytest.fixture(scope="module")
def search():
    return HelpSearch()


def codes(results):
    return [found.entry.code for found in results]


# Questions, with a part of the code that the first answer must have.
@pytest.mark.parametrize("question, code", [
    ("getting louder", "\\<"),
    ("How do I make the music get gradually louder?", "\\<"),
    ("getting quieter", "\\>"),
    ("short detached notes", "-."),
    ("join two notes together smoothly", "c4( "),
    ("how do I hold a note for longer", "~"),
    ("same note tied over the bar line", "~"),
    ("pause on the last note", "\\fermata"),
    ("three notes in the space of two", "\\tuplet"),
    ("how do I write F sharp", "cis"),
    ("start with an upbeat", "\\partial"),
    ("first time bar and second time bar", "\\alternative"),
    ("play this section twice", "\\repeat volta"),
    ("transpose for alto sax", "\\transpose"),
    ("7/8 time", "\\time"),
    ("remove the time signature", "\\omit"),
    ("put words under the notes", "\\addlyrics"),
    ("guitar chords above the melody", "\\chords"),
    ("piano with left hand and right hand", "PianoStaff"),
    ("two different rhythms at the same time", "\\\\"),
    ("quarter note rest", "r4"),
    ("bars of rest", "R1"),
    ("add the name of the composer", "\\header"),
])
def test_plain_question_finds_the_syntax(search, question, code):
    assert code in codes(search.find(question))[0]


def test_hairpin_finds_both_directions(search):
    assert codes(search.find("hairpin")) == ["c4\\< d e f\\!", "c4\\> d e f\\p"]


def test_question_about_several_things_finds_each(search):
    found = " ".join(codes(search.find(
        "triplet of quavers slurred into a dotted minim")))
    for code in ("\\tuplet", "c4( ", "c4.", "c8"):
        assert code in found


@pytest.mark.parametrize("question, code", [
    ("\\<", "\\<"), ("~", "~"), ("\\repeat", "\\repeat"), ("what is \\partial?", "\\partial"),
    ("\\triplet", "\\tuplet"),  # a wrong guess at a command
])
def test_code_can_be_searched(search, question, code):
    assert code in codes(search.find(question))[0]


@pytest.mark.parametrize("question", ["wobbly banana", "glissando", "@@"])
def test_unknown_subject_finds_nothing(search, question):
    assert search.find(question) == []


@pytest.mark.parametrize("question", ["", "  ", "how do I"])
def test_question_without_a_subject_is_not_a_search(search, question):
    assert search.find(question) is None


def test_every_entry_is_found_by_its_own_description(search):
    for section in SECTIONS:
        for entry in section.entries:
            assert entry in [found.entry for found in search.find(entry.meaning)[:3]]


def test_every_other_phrase_finds_its_entry(search):
    for section in SECTIONS:
        for entry in section.entries:
            for phrase in entry.also.split(","):
                results = search.find(phrase)
                assert results is not None, phrase
                assert entry in [found.entry for found in results], phrase


def test_every_start_of_a_question_can_be_searched(search):
    question = "“How’s \\< different from (cresc.)?” - é 3/4!"
    for end in range(len(question) + 1):
        search.find(question[:end])
