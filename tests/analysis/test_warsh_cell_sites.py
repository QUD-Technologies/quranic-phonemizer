"""Transformed cells at the Warsh sites whose spelling is hardest to divide."""
from __future__ import annotations

import pytest

from quranic_phonemizer import Phonemizer


def _cells(ref: str, **variants: str) -> list[list[tuple[str, str, str, str]]]:
    """Per word: each cell's text, status, owned sounds and shown sounds."""
    result = Phonemizer(riwayah="warsh", variants=variants).analyse(ref)
    sounds = result.analysis.sounds

    def tokens(ids) -> str:
        return " ".join(sounds[item.value].token for item in ids)

    return [
        [
            (
                cell.text, cell.status.value,
                tokens(cell.owned_sound_ids), tokens(cell.presented_sound_ids),
            )
            for cell in word.columns
        ]
        for word in result.cells(spelling="transformed").words
    ]


@pytest.mark.parametrize(("ref", "ending"), (
    # The small meem of `جَزَآءَۢ` and `مَآءَۢ` falls with the tanween it carries.
    ("5:40:5", [
        ("ء", "present", "ʔ", ""), ("َ", "replaced", "", "a:"),
        ("ا", "inserted", "a:", ""), ("ۢ", "dropped", "", ""),
    ]),
    ("23:18:4", [
        ("ء", "present", "ʔ", ""), ("َ", "replaced", "", "a:"),
        ("ا", "inserted", "a:", ""), ("ۢ", "dropped", "", ""),
    ]),
    # `أُمَّةٗ` keeps its own vowel after a softened hamza opens the next word.
    ("23:44:8", [
        ("مّ", "present", "m̃", ""), ("َ", "present", "a", ""),
        ("هْ", "replaced", "h", ""), ("ٗ", "dropped", "", ""),
    ]),
))
def test_a_stop_leaves_each_ending_with_its_letter(ref, ending):
    (word,) = _cells(ref)
    assert word[-len(ending):] == ending


def test_the_ishmam_shares_the_cell_of_its_letter():
    (word,) = _cells("11:76:5")
    assert word[:2] == [
        ("س۬", "present", "s", ""), ("ےٓ", "present", "i:", ""),
    ]


def test_a_naql_article_starts_on_its_lam():
    (word,) = _cells("53:49:4")
    assert word[2:6] == [
        ("ل", "replaced", "l", ""), ("ُ", "present", "", "u:"),
        ("ا", "dropped", "", ""), ("و", "present", "u:", ""),
    ]


def test_an_unread_small_yaa_is_dropped():
    (word,) = _cells("27:37:8")
    assert word[-2:] == [("ۦ", "dropped", "", ""), ("َ", "dropped", "", "")]


@pytest.mark.parametrize("ref", ("6:167:20-7:1:2", "31:33:26-32:1:1"))
def test_opening_letters_take_the_tanween_of_the_surah_before(ref):
    words = _cells(ref)
    opening = next(word for word in words if word[1][0] == "ل" and word[0][0] == "أ")
    before = words[words.index(opening) - 1]

    assert before[-1] == ("ٌ", "present", "u n", "a")
    assert opening[:2] == [("أ", "dropped", "", ""), ("ل", "present", "l", "")]


def test_opening_letters_carry_the_vowel_of_the_word_after():
    opening, following = _cells("29:1:1-29:1:2")

    assert opening[-2:] == [("م", "present", "m", ""), ("َ", "inserted", "a", "")]
    assert following[0] == ("اَ", "dropped", "", "")
