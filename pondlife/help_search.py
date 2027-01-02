"""Finds the help entries that answer a question in plain language.

There is no language model: a question is a set of words, and each entry scores by the
words that it shares with the question. Rare words count for more, so that "bar" in a
question about triplets does not bring up every kind of bar line.
"""

import math
import re
from collections import Counter
from typing import NamedTuple

from .i18n import _
from .syntax import SECTIONS, Entry, Section

STOP_WORDS = frozenset(
    # Translators: words that say nothing about the subject of a question, such as "how
    # do I". The help search ignores them. Use those of your language.
    _("a about add an and any are as at be by can could create do does for from "
      "get gets getting give go goes going has have help how i if in insert into is "
      "it its like make makes making me music my need of on or play please put "
      "render score should show so some something syntax than that the their them "
      "then there these thing this to type use using want way what when where which "
      "will with would write writing you").split())

# How much a match counts, by where the word is in the entry.
DESCRIPTION, CODE, SECTION = 1.0, 0.6, 0.4
OTHER_FORM = 0.9  # the question has another form of the word: "loud" for "louder"
START_ONLY = 0.5  # the question has only the start of the word, as while typing
PHRASE = 0.5  # extra, when the question has every word of one of the entry's phrases
CLOSE_TO_BEST = 0.5  # entries below this share of the best score are left out
UNDERSTOOD = 0.3  # share of the question that must be found, or nothing is


class Found(NamedTuple):
    section: Section
    entry: Entry


def _stem(word: str) -> str:
    """Cut English endings, so that "slurred" and "slurs" both become "slur".

    The result need not be a word, since it is only compared with other results.
    """
    while True:
        for ending in ("'s", "ing", "ed", "er", "s", "e"):
            rest = word.removesuffix(ending)
            if rest != word and len(rest) >= 3 and re.search("[aeiouy]", rest):
                break
        else:
            return word
        if rest[-1] == rest[-2] and rest[-1] not in "aeiou":
            rest = rest[:-1]  # "slurr"
        word = rest


def _words(text: str) -> list[str]:
    text = text.casefold().replace("’", "'")
    return [word for word in re.findall(r"[^\W_]+(?:'[^\W_]+)?", text)
            if word not in STOP_WORDS]


class _Indexed:
    """An entry with its words, each with how much a match counts."""

    def __init__(self, section: Section, entry: Entry):
        self.found = Found(section, entry)
        self.literal = f"{entry.code}\n{entry.also}".casefold()
        phrases = [_words(text) for text in
                   (*re.split("[,.:]", entry.meaning), *entry.also.split(","))]
        self.phrases = {frozenset(map(_stem, phrase)) for phrase in phrases if phrase}
        self.words: dict[str, float] = {}
        for words, weight in (
            (_words(section.title), SECTION),
            # Note names and durations are in nearly every example.
            (re.findall(r"[a-z]{3,}", entry.code.casefold()), CODE),
            ((word for phrase in phrases for word in phrase), DESCRIPTION),
        ):
            self.words.update(dict.fromkeys(words, weight))
        self.stems: dict[str, float] = {}
        for word, weight in self.words.items():
            stem = _stem(word)
            self.stems[stem] = max(weight, self.stems.get(stem, 0))

    def match(self, word: str) -> float:
        exact = self.words.get(word, 0)
        other_form = OTHER_FORM * self.stems.get(_stem(word), 0)
        start = max((weight for other, weight in self.words.items()
                     if other.startswith(word)), default=0)
        return max(exact, other_form, START_ONLY * start)


class HelpSearch:
    def __init__(self, sections: list[Section] = SECTIONS):
        self._entries = [_Indexed(section, entry)
                         for section in sections for entry in section.entries]
        self._counts = Counter(stem for entry in self._entries for stem in entry.stems)

    def _rarity(self, count: int) -> float:
        return math.log(1 + len(self._entries) / max(count, 1))

    def find(self, question: str) -> list[Found] | None:
        """The entries that fit the question, best first.

        None means that the question does not say anything yet, as in "how do I".
        """
        words, code = self._parse(question)
        if not words and not code:
            return None
        scores = [0.0] * len(self._entries)
        best_for_a_word = set()
        understood = total = 0.0
        matches = [[float(text in entry.literal) for entry in self._entries]
                   for text in code]
        matches += [[entry.match(word) for entry in self._entries] for word in words]
        for values in matches:
            rarity = self._rarity(sum(value > 0 for value in values))
            total += rarity
            best = max(values)
            if not best:
                continue
            understood += rarity * best
            for index, value in enumerate(values):
                scores[index] += rarity * value
        if understood < UNDERSTOOD * total:
            return []

        stems = set(map(_stem, words))
        for index, entry in enumerate(self._entries):
            scores[index] += PHRASE * max(
                (sum(self._rarity(self._counts[stem]) for stem in phrase)
                 for phrase in entry.phrases if phrase <= stems), default=0)
        # A question can be about several things: "a triplet slurred to a dotted minim".
        for values in matches:
            if best := max(values):
                best_for_a_word.add(max(
                    (index for index, value in enumerate(values) if value == best),
                    key=scores.__getitem__))
        limit = CLOSE_TO_BEST * max(scores)
        order = sorted(range(len(scores)), key=lambda index: -scores[index])
        return [self._entries[index].found for index in order
                if scores[index] and (scores[index] >= limit or index in best_for_a_word)]

    def _parse(self, question: str) -> tuple[list[str], list[str]]:
        """Separate the words of a question from the pieces of code in it."""
        words, code = [], []
        parts = question.casefold().split()
        for part in parts:
            if part[0].isalnum() or part[0] in "\"“‘(":
                part = part.strip("?!.,;:\"“”‘’()") or part
            if re.fullmatch(r"[\w'’]+", part):
                words += _words(part)
            elif any(part in entry.literal for entry in self._entries):
                code.append(part)
            else:  # such as "\triplet", a guess at a command
                words += _words(part) or [part]
        if len(parts) > 1:
            # Names of notes say little, and the punctuation is not meant as code.
            words = [word for word in words if len(word) > 1] or words
            code = [part for part in code if part not in ("?", "!", ".", ",", "-")]
        return list(dict.fromkeys(words)), list(dict.fromkeys(code))
