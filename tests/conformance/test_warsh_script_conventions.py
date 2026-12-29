"""Places where the King Fahd Warsh drawing differs from what is said.

Each row is one drawing convention: the drawn word alone does not spell the
sound, so the family is pinned here by canonical words and exact phonemes.
"""
from __future__ import annotations

import pytest

from quranic_phonemizer import Phonemizer
from quranic_phonemizer.api import alphabet, recitation
from quranic_phonemizer.model.address import Riwayah, Script, VerseRef
from quranic_phonemizer.model.canon import CanonLetter, Quality
from quranic_phonemizer.phonemize.legacy_views import phonemes_by_word
from quranic_phonemizer.riwayat.warsh.hamza_meetings import rows_by_target
from quranic_phonemizer.riwayat.warsh.resources import corpus
from tests.support.boundary import plan_for


def _read(ref: str, count: int = 1, **boundary) -> tuple[str, ...]:
    package = recitation(Riwayah.WARSH)
    surah, ayah, word = (int(part) for part in ref.split(":"))
    verse = VerseRef(surah, ayah)
    words = package.words(verse)
    built = package.build(package.read(Script.UTHMANI, verse, words))
    plan = plan_for(len(words), **(boundary or {"ibtidaa": word, "waqf": word + count}))
    by_word = phonemes_by_word(
        package.perform(built.score, plan), built.score, alphabet(),
    )
    return tuple("".join(by_word[word - 1 + i]) for i in range(count))


#: Canonical first word, words read, phonemes read on into the next word. The
#: base alphabet writes an eased hamza like a full one.
CASES = {
    # the lam of al-layl behind a prefix: no shadda and no fatha drawn
    "bil-layl": ("6:60:4", 1, ("billajli",)),
    "wal-layl": ("89:4:1", 1, ("wallajli",)),
    "wa-bil-layl": ("37:138:1", 1, ("wabillajli",)),
    # the inclination dot stands for the fatha, so the alif is no wasl
    "aataa-hum": ("3:170:3", 1, ("ʔa:tɛ:humu",)),
    "fa-aawaa-kum": ("8:26:12", 1, ("faʔa:wɛ:kum",)),
    "aathaari-himaa": ("18:64:8", 1, ("ʔa:θɛ:rihima:",)),
    # two words drawn as one, with the moved hamza still drawn
    "aw-amina": ("7:98:1", 1, ("ʔawamina",)),
    # the plural allati drawn like the singular
    "allati": ("12:50:15", 2, ("ʔañiswati", "lla:ti:")),
    # a rounded dot for the second hamza after the interrogative one
    "a-ushhiduu": ("43:19:8", 1, ("ʔaʔuʃhidu:",)),
    # a changed hamza that opens on a long a
    "haaulaai-aalihatan": ("21:99:3", 2, ("ha:ʔula:ʔi", "ja:lihata")),
    "samaai-aayatan": ("26:4:6", 2, ("ʔassama:ʔi", "ja:jataŋ")),
    # the dot under the lam of allaai is the eased hamza; its yaa is silent
    "allaai": ("65:4:1", 2, ("walla:ʔi", "jaʔisna")),
    # a long vowel before a hamza, left out of the text
    "li-yasuuuu": ("17:7:12", 1, ("lijasu:ʔu:",)),
    "khatiiatii": ("26:82:6", 1, ("xaˤtˤi:ʔati:",)),
    "al-bariiah": ("98:7:9", 1, ("ʔalbari:ʔah",)),
    # naql puts a fatha before the raa, whatever came before the hamza
    "idh-arsalnaa": ("51:38:3", 2, ("ʔiða", "rˤsalna:hu")),
    # a silent waw without its silence mark
    "ulaaika": ("46:32:15", 1, ("ʔula:ʔika",)),
}


@pytest.mark.parametrize(("ref", "count", "expected"), CASES.values(), ids=CASES)
def test_a_drawing_convention_reads_its_sound(ref, count, expected):
    assert _read(ref, count) == expected


@pytest.mark.parametrize(
    ("ref", "expected"),
    {
        "21:45:8": ("ʔadduʕa:ʔa", "ʔiða:"),
        "33:45:2": ("ʔañabi:ʔu", "wiña:"),
        "33:6:1": ("ʔañabi:ʔu", "wawlɛ:"),
        "33:53:7": ("ʔañabi:ʔ", "i:lla:"),
        "47:18:9": ("ʒa:ʔ", "a:ʃra:tˤuha:"),
    }.items(),
)
def test_a_late_or_nafi_only_meeting_is_read(ref, expected):
    got = _read(ref, 2)
    assert tuple(word.replace("rˤaˤ", "ra") for word in got) == expected


def test_every_written_meeting_is_registered():
    """Derived from the Warsh text itself, so no count can close it early."""
    package = recitation(Riwayah.WARSH)
    known = rows_by_target()
    missing = []
    for verse in sorted({location.verse for location in corpus().entries}):
        words = package.words(verse)
        score = package.build(package.read(Script.UTHMANI, verse, words)).score
        for left, right in zip(score.words, score.words[1:]):
            if not left.slots or not right.slots:
                continue
            first, second = left.slots[-1], right.slots[0]
            if (
                first.letter is CanonLetter.HAMZA
                and first.nucleus.quality in set(Quality)
                and first.nucleus.is_short
                and second.letter is CanonLetter.HAMZA
                and second.onset.name != "WASL"
                and right.location not in known
            ):
                missing.append(str(right.location))
    assert missing == []


def test_part_of_a_verse_does_not_end_on_a_verse_head():
    package = recitation(Riwayah.WARSH)
    verse = VerseRef(20, 5)
    words = package.words(verse)[:2]
    built = package.build(package.read(Script.UTHMANI, verse, words))
    assert built.score.words[-1].slots[-1].nucleus.quality is not Quality.TAQLIL


@pytest.mark.parametrize("ref", (
    "2:73:5", "2:260:7", "3:49:27", "22:6:7", "30:19:9", "30:50:7",
    "30:50:13", "36:12:3", "36:78:8", "41:39:16", "42:9:10", "57:17:4",
))
def test_the_second_yaa_of_yuhyi_sounds_only_at_a_stop(ref):
    word = int(ref.rsplit(":", 1)[1])
    assert _read(ref, ibtidaa=word, waqf=word)[0].endswith("ħji:")
    assert _read(ref)[0].endswith("ħji")


def test_the_divine_lam_is_heavy_after_the_openings_fatha():
    result = Phonemizer(riwayah="warsh").analyse("3:1:1-3:1:3")
    assert result.phonemes(by="word")[1] == ("lˤlˤ", "aˤ:", "h", "u")
