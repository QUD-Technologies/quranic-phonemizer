"""A word read with the same sounds gets the same cells in Hafs and Warsh.

The two scripts draw a word differently, so a cell is compared by what it says:
its letter, the sounds it owns and shows, and its rules. Whether that letter
was written, replaced or inserted is the script's affair. Whatever else the two
may differ in is listed here with its reason.
"""
from __future__ import annotations

import re
from collections import Counter
from functools import lru_cache

import pytest

from quranic_phonemizer import Phonemizer
from quranic_phonemizer.analysis.cells.dtos import CellRole, CellStatus
from quranic_phonemizer.riwayat.warsh.resources import corpus

#: One letter per shape, whatever script or seat it is drawn with.
_LETTER = str.maketrans({
    **dict.fromkeys("ىےۓۦۧ", "ي"), **dict.fromkeys("ٱٰ", "ا"), "ۥ": "و",
    **dict.fromkeys("أإؤئٕٔ", "ء"),
})
_SEATED_HAMZA = re.compile("[اوي]ء")
_MARKS = re.compile("[\u064b-\u065f\u06d6-\u06ed\u0640]")
_IQLAB_MEEM = frozenset("ۭۢ")
_SEEN_ON_SAAD = frozenset("ۣۜ")

#: Each reading has its own alifs that wasl drops and a stop keeps.
_PAUSAL_ALIF = "pausal_alif"
#: Warsh alone lengthens the leen of `شَےْءٖ` in every state; Hafs only names it
#: where a stop makes it a leen.
_LEENS = frozenset({"madd_leen", "madd_leen_mahmuz"})

#: Canonical words that the two scripts spell with different letters.
_SPELLED_APART = {
    "7:137:13": "Hafs writes an open taa, Warsh a tied one",
    "14:5:13": "Warsh writes a second yaa",
    "18:1:11": "Hafs writes the sakt on a plain alif, Warsh a tanween",
    "11:77:5": "Warsh writes the ishmam in place of the kasra",
    "29:33:6": "Warsh writes the ishmam in place of the kasra",
    "67:27:4": "Warsh writes the ishmam in place of the kasra",
}


def _letter(text: str) -> str:
    return _SEATED_HAMZA.sub("ء", _MARKS.sub("", text.translate(_LETTER)))


def _rule_names(names: set[str]) -> frozenset[str]:
    if "madd_badal" in names:
        # Warsh's badal has its own length; in Hafs it is also a natural madd.
        names -= {"madd_tabii"}
    return frozenset(names - {_PAUSAL_ALIF})


def _cells(word, first: int, rule_of) -> list[tuple]:
    """What each shown cell of a word says, its sounds counted from the
    word's first."""
    out: list[tuple] = []
    unread = ""
    owned = {sound for cell in word.columns for sound in cell.owned_sound_ids}
    for cell in word.columns:
        if cell.status is CellStatus.DROPPED:
            unread = _letter(cell.text)
            continue
        rides = cell.role in {CellRole.HARAKA, CellRole.TANWEEN}
        if rides and not cell.owned_sound_ids and owned.issuperset(
            cell.presented_sound_ids
        ):
            # A fatha that only shows its carrier's sound may go unwritten, as
            # in `لِلهِ`, or share the carrier's cell, as in `لَأٓيَةٗ`.
            continue
        says = (
            "" if rides else _letter(cell.text),
            tuple(sound.value - first for sound in cell.owned_sound_ids),
            tuple(sound.value - first for sound in cell.presented_sound_ids),
            _rule_names({rule_of[item] for item in cell.rule_occurrence_ids}),
        )
        if cell.text in _IQLAB_MEEM and says[1]:
            # Warsh writes the iqlab on a small meem beside the noon or the
            # tanween that owns its sound in Hafs.
            if unread == "ن":
                says = unread, *says[1:]
            else:
                _, vowel, shown, rules = out.pop()
                says = "", vowel + says[1], shown + says[2], rules | says[3]
        unread = ""
        out.append(says)
    return out


def _differences(hafs: list[tuple], warsh: list[tuple]) -> tuple[Counter, Counter]:
    lengthened = {
        owned for _, owned, _, rules in warsh if "madd_leen_mahmuz" in rules
    }
    left, right = (
        Counter(
            (text, owned, shown, rules - _LEENS if owned in lengthened else rules)
            for text, owned, shown, rules in cells
        )
        for cells in (hafs, warsh)
    )
    return left - right, right - left


def _silent(word) -> list[str]:
    """Cells shown as read that neither own nor show a sound. The unread half
    of a seen written on a saad stays, for the other choice."""
    return [
        cell.text for cell in word.columns
        if cell.status is not CellStatus.DROPPED
        and not cell.owned_sound_ids and not cell.presented_sound_ids
        and not any(
            mark in other.text for other in word.columns for mark in _SEEN_ON_SAAD
        )
    ]


def _shown_twice(word) -> list[str]:
    """Harakas after the first that show one long vowel."""
    seen, extra = set(), []
    for cell in word.columns:
        if cell.role is CellRole.HARAKA:
            extra += [cell.text] if seen.intersection(cell.presented_sound_ids) else []
            seen.update(cell.presented_sound_ids)
    return extra


@lru_cache(maxsize=None)
def _canonical_of_source() -> dict[str, str]:
    """Warsh words that stand for exactly one canonical word."""
    pairs = [
        (str(entry.sources[0].location).partition(":")[2], str(location))
        for location, entry in corpus().entries.items()
        if len(entry.sources) == 1
    ]
    counts = Counter(source for source, _ in pairs)
    return {source: name for source, name in pairs if counts[source] == 1}


def _words(riwayah: str, surah: int, plan: str) -> dict[str, tuple]:
    """Each canonical word's sounds, those of its neighbours, and its cells."""
    phonemizer = Phonemizer(riwayah=riwayah)
    canonical = _canonical_of_source() if riwayah == "warsh" else None
    plain = phonemizer.analyse(str(surah)).analysis
    stops = [word.ref for word in plain.words] if plan == "stopped" else ()
    result = phonemizer.analyse(str(surah), stop_refs=stops)
    bundle = result.analysis
    rule_of = {item.id: item.rule_id.value for item in bundle.rule_occurrences}
    view = result.cells(spelling="transformed")
    sounds = [
        tuple(bundle.sounds[item.value].token for item in word.sound_ids)
        for word in bundle.words
    ]
    out = {}
    for at, (word, cells) in enumerate(zip(bundle.words, view.words, strict=True)):
        name = word.ref if canonical is None else canonical.get(word.ref)
        if name is None or not word.sound_ids:
            continue
        around = sounds[max(at - 1, 0):at + 2]
        first = word.sound_ids[0].value
        out[name] = around, _cells(cells, first, rule_of), _silent(cells) + _shown_twice(cells)
    return out


@pytest.mark.parametrize("plan", ("joined", "stopped"))
@pytest.mark.parametrize("surah", [
    pytest.param(surah, marks=() if surah >= 78 else pytest.mark.slow)
    for surah in range(1, 115)
])
def test_the_same_sounds_get_the_same_cells(surah, plan):
    hafs, warsh = (_words(name, surah, plan) for name in ("hafs", "warsh"))
    assert not {
        (name, tuple(spare))
        for words in (hafs, warsh) for name, (_, _, spare) in words.items()
        if spare
    }
    shared = [
        name for name in hafs.keys() & warsh.keys()
        if hafs[name][0] == warsh[name][0] and name not in _SPELLED_APART
    ]
    assert shared
    found = {name: _differences(hafs[name][1], warsh[name][1]) for name in shared}
    assert not {name: sides for name, sides in found.items() if any(sides)}
