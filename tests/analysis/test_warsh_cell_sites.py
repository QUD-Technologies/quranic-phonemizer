"""Transformed cells at the Warsh sites whose spelling is hardest to divide."""
from __future__ import annotations

from unicodedata import normalize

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


def _rules(ref: str, riwayah: str = "warsh"):
    """Per word: each cell's text and the rules placed on it."""
    result = Phonemizer(riwayah=riwayah).analyse(ref)
    rules = result.analysis.rule_occurrences
    return [
        [
            (cell.text, {rules[item.value].rule_id.value
                         for item in cell.rule_occurrence_ids})
            for cell in word.columns
        ]
        for word in result.cells(spelling="transformed").words
    ]


@pytest.mark.parametrize(("ref", "opening"), (
    # Naql moves the first vowel of `اَ۟شْهِدُواْ` to the word before it.
    ("43:18", [("أ", "replaced", "ʔ̞", ""), ("ُ", "inserted", "u", "")]),
    # The long vowel of `اَ۟لَ` is written nowhere.
    ("15:61:2-15:61:3", [
        ("أ", "replaced", "ʔ̞", ""), ("َ", "inserted", "", "a:"),
        ("ا", "inserted", "a:", ""),
    ]),
))
def test_an_eased_hamza_and_its_vowel_have_their_own_cells(ref, opening):
    word = next(word for word in _cells(ref) if word[0] == opening[0])
    assert word[:len(opening)] == opening


@pytest.mark.parametrize("ref", (
    "33:4:12-33:4:13",
    "33:4:12", "58:2:12", "65:4:1", "65:4:12",
))
def test_an_eased_hamza_with_a_vowel_has_no_sukun(ref):
    word = _cells(ref)[0]
    assert word[-2:] == [
        ("ء", "replaced", "ʔ̞", ""), ("ِ", "inserted", "i", ""),
    ]


@pytest.mark.parametrize("ref", ("33:4:12", "58:2:12", "65:4:1", "65:4:12"))
def test_a_stop_on_the_ibdal_yaa_keeps_its_sukun(ref):
    (word,) = _cells(ref, allai_waqf="ibdal_yaa")
    assert word[-1] == ("ےْ", "present", "j", "")


@pytest.mark.parametrize(("ref", "noon", "ending"), (
    ("17:90:10", ("ن", "ۢ"), ("َ", "ا")),
    ("56:6:3", ("ن", "ۢ"), ("َ", "ا")),
    # The small meem of `وَمُبَشِّراَۢ` belongs to the tanween.
    ("61:6:18", None, ("َ", "ۢ", "ا")),
))
def test_a_small_meem_is_grouped_with_the_letter_it_rides(ref, noon, ending):
    result = Phonemizer(riwayah="warsh").analyse(ref)
    (word,) = result.cells(spelling="transformed").words
    columns = {column.id: column for column in word.columns}
    groups = [
        tuple(columns[item].text for item in group.column_ids)
        for group in word.groups
    ]

    assert groups[-1] == ending
    assert noon is None or noon in groups
    for group in word.groups:
        owned = {
            sound for item in group.column_ids
            for sound in columns[item].owned_sound_ids
        }
        assert set(group.sound_ids) <= owned


def test_an_alif_read_as_a_yaa_is_drawn_as_one():
    (word,) = _cells("19:18:6")
    assert word[2:4] == [("ي", "replaced", "j", ""), ("َ", "present", "a", "")]


@pytest.mark.parametrize("ref", ("26:82:6", "98:6:16", "98:7:9"))
def test_a_printed_long_yaa_before_a_hamza_is_kept(ref):
    (word,) = _cells(ref)
    at = word.index(("يٓ", "present", "i:", ""))
    assert word[at + 1:at + 3] == [
        ("ٔ", "present", "ʔ", ""), ("َ", "present", "a", ""),
    ]


def test_a_dagger_alif_carries_the_length_it_writes():
    word = _cells("2:70:17-2:70:18")[-1]
    assert ("َ", "present", "", "a:") in word
    assert ("ٰ", "present", "a:", "") in word
    assert not any(status == "inserted" and text == "ا" for text, status, *_ in word)


def test_a_long_letter_read_in_the_next_word_is_dropped():
    words = _cells("6:71:28-6:71:29")
    assert words[0][-1] == ("ى", "dropped", "", "")
    assert _rules("6:71:28-6:71:29")[0][-1] == ("ى", {"iltiqa_shortening"})


def test_a_madd_stays_on_the_word_that_reads_it():
    before, after = _rules("2:139:13-2:139:14")
    assert not any("madd_lazim" in rules for _, rules in before)
    assert any("madd_lazim" in rules for _, rules in after)


@pytest.mark.parametrize(("riwayah", "ref"), (
    ("warsh", "2:72:5-2:72:6"), ("hafs", "2:73:5-2:73:6"),
))
def test_a_shortened_vowel_carries_its_rule(riwayah, ref):
    word = _rules(ref, riwayah)[0]
    assert any("iltiqa_shortening" in rules for _, rules in word)


@pytest.mark.parametrize("riwayah", ("hafs", "warsh"))
def test_a_munfasil_after_a_hamza_loses_its_maddah_at_a_stop(riwayah):
    result = Phonemizer(riwayah=riwayah).analyse("12:16:1")
    column = result.cells(spelling="transformed").words[0].columns[-1]
    assert (column.text, column.status.value) == ("و", "replaced")


def test_a_word_written_as_two_keeps_its_space():
    result = Phonemizer(riwayah="warsh").analyse("72:16")
    assert normalize("NFC", result.analysis.words[0].text) == normalize(
        "NFC", "وَأَن لَّوِ"
    )


@pytest.mark.parametrize("riwayah", ("hafs", "warsh"))
def test_a_qalqala_echo_follows_its_letter(riwayah):
    result = Phonemizer(riwayah=riwayah).analyse("38:1:1")
    sounds = result.analysis.sounds
    column = result.cells(spelling="transformed").words[0].columns[-1]
    assert [sounds[item.value].token for item in column.owned_sound_ids] == [
        "d", "Q",
    ]


@pytest.mark.parametrize("dhat_yaa", ("taqlil", "fath"))
@pytest.mark.parametrize("ref", ("87:1:4", "87:11:2", "92:15:4", "92:17:2"))
def test_a_maqsura_printed_with_dots_is_drawn_without_them(ref, dhat_yaa):
    (word,) = _cells(ref, dhat_yaa=dhat_yaa)
    text, status, owned, _ = word[-1]
    assert (text, status) == ("ىٰ", "replaced")
    assert owned.endswith(":")


def test_a_full_imala_keeps_its_yaa():
    (word,) = _cells("20:1:1")
    assert word[-1][0] == "ي"


@pytest.mark.parametrize(("riwayah", "ref", "others"), (
    ("warsh", "3:65:1", {"ha_antum": "ithbat"}),
    ("warsh", "3:119:1", {"ha_antum": "ithbat"}),
    ("warsh", "4:108:1", {"ha_antum": "ithbat"}),
    ("warsh", "3:15:2", {}), ("hafs", "41:44:8", {}),
))
def test_article_tashil_draws_only_the_words_it_reaches(riwayah, ref, others):
    without, chosen = (
        Phonemizer(riwayah=riwayah, variants={**others, **article})
        .analyse(ref).cells(spelling="transformed")
        for article in ({}, {"istifham_article": "tashil"})
    )
    assert chosen.words == without.words


@pytest.mark.parametrize("ref", (
    "6:78:2", "6:79:2", "16:85:2", "16:86:2", "18:52:1", "33:22:2",
))
def test_a_short_taqlil_is_named_on_the_haraka_that_sounds_it(ref):
    result = Phonemizer(riwayah="warsh").analyse(ref, stop_refs=(ref,))
    short = next(
        one for one in result.analysis.rule_occurrences
        if one.rule_id.value == "taqlil"
    )
    (word,) = result.cells(spelling="transformed").words
    named = [
        column for column in word.columns
        if short.id in column.rule_occurrence_ids
    ]
    assert [column.owned_sound_ids for column in named] == [short.sound_ids]


# Warsh: اَ۟لِهَةٗ
@pytest.mark.parametrize("ref", ("21:98:4", "21:98:3-21:98:4"))
def test_the_seat_dot_carries_the_length_no_letter_writes(ref):
    result = Phonemizer(riwayah="warsh").analyse(ref)
    word = result.cells().words[-1]
    seat, haraka = word.columns[:2]
    length = result.words[-1].sound_ids[1]
    assert length in seat.owned_sound_ids
    assert haraka.owned_sound_ids == ()
    assert "madd_badal" in {
        one.rule_id.value for one in result.rule_occurrences
        if one.id in seat.rule_occurrence_ids
    }


# Warsh: أَوَاَمِنَ
def test_a_deleted_qata_is_one_cell_with_the_haraka_it_left():
    (word,) = _cells("7:97:1")
    assert word[2:6] == [
        ("و", "present", "w", ""), ("َ", "present", "a", ""),
        ("اَ", "dropped", "", ""), ("م", "present", "m", ""),
    ]


# Warsh: قَلِيلاً ا۟وْلَٰٓئِكَ
@pytest.mark.parametrize(("spelling", "vowel"), (("source", "۟"), ("transformed", "ُ")))
def test_a_dot_moved_by_naql_stays_as_written_in_the_source(spelling, vowel):
    view = Phonemizer(riwayah="warsh").analyse("3:76:8-3:76:9").cells(spelling=spelling)
    assert [column.text for column in view.boundaries[0].columns][-1] == vowel


# Warsh: أَلَٓمِّٓۖ
def test_an_opening_keeps_the_marks_written_on_its_letters():
    result = Phonemizer(riwayah="warsh").analyse("3:1:1")
    assert normalize("NFC", result.words[0].text) == normalize("NFC", "أَلَٓمِّٓ")
    (word,) = result.cells().words
    assert sorted("".join(column.text for column in word.columns)) == sorted(
        result.words[0].text
    )


# Warsh: وَقُرُوناَۢ
def test_a_stop_is_why_a_small_meem_falls():
    result = Phonemizer(riwayah="warsh").analyse("25:38:5", stop_refs=("25:38:5",))
    meem = next(
        column for column in result.cells(spelling="transformed").words[0].columns
        if column.text == "ۢ"
    )
    assert result.rule_occurrences[meem.silence.value].rule_id.value == "waqf_diacritic_drop"
    assert meem.silence in meem.rule_occurrence_ids


# Warsh: هَآنتُمُۥٓ
# Warsh: هَآنتُمْ
@pytest.mark.parametrize("ref", ("3:119:1", "4:108:1"))
def test_an_added_length_leaves_the_written_vowel_on_its_letter(ref):
    result = Phonemizer(riwayah="warsh", variants={"ha_antum": "ithbat"}).analyse(ref)
    haa, fatha, length = result.cells(spelling="transformed").words[0].columns[:3]
    assert length.status.value == "inserted"
    assert fatha.presented_sound_ids == length.owned_sound_ids
    assert fatha.attached_to_column_id == haa.id


# Warsh: ا۟لَ
@pytest.mark.parametrize("option", ("ibdal", "tashil"))
@pytest.mark.parametrize(("ref", "word"), (
    ("15:61:2-15:61:3", "15:61:3"), ("54:41:2-54:41:3", "54:41:3"),
))
def test_a_length_before_the_letter_stopped_on_is_arid(option, ref, word):
    result = Phonemizer(
        riwayah="warsh", variants={"jaa_aal": option}
    ).analyse(ref, stop_refs=(word,))
    assert "madd_arid_lissukun" in {
        one.rule_id.value for one in result.rule_occurrences
    }


# Warsh: لِقَآءَنَا اَ۪يتِ
# Warsh: أَنِ اِ۪يتِ
@pytest.mark.parametrize(("ref", "word"), (
    ("10:15:10-10:15:11", "10:15:11"), ("26:9:5-26:9:6", "26:9:6"),
))
def test_a_softened_hamza_before_the_letter_stopped_on_is_arid(ref, word):
    result = Phonemizer(riwayah="warsh").analyse(ref, stop_refs=(word,))
    rules = [one.rule_id.value for one in result.rule_occurrences]
    assert "madd_arid_lissukun" in rules
    assert "madd_tabii" not in rules
