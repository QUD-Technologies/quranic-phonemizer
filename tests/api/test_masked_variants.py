"""A choice the boundaries leave nothing to decide changes nothing."""
from __future__ import annotations

import pytest

from quranic_phonemizer import Phonemizer, supported_riwayat, variant_catalogue


def _places():
    """One place of each requirement of each selector, and its options."""
    for riwayah in supported_riwayat():
        for row in variant_catalogue(riwayah):
            required = {
                place["requires"]: place for place in reversed(row["occurrences"])
                if place["requires"] != "all"
            }
            for requires, place in required.items():
                for option in row["options"][1:]:
                    yield pytest.param(
                        riwayah, row["id"], option, place["word_refs"],
                        id=f"{riwayah}-{row['id']}-{option}-{requires}",
                    )


def _read(riwayah: str, variants: dict, ref: str, stops: tuple[str, ...]):
    result = Phonemizer(riwayah=riwayah, variants=variants).analyse(
        ref, stop_refs=stops
    )
    analysis = result.analysis
    return result, (
        analysis.sounds, analysis.rule_occurrences, analysis.mergers,
        result.cells(spelling="transformed").words,
    )


@pytest.mark.parametrize(("riwayah", "variant", "option", "words"), tuple(_places()))
def test_a_masked_choice_changes_nothing(riwayah, variant, option, words):
    chapter, verse, _ = map(int, words[0].split(":"))
    whole = f"{chapter}:{verse}"
    tried = 0
    for ref, stops in (
        (words[0], (words[0],)), (whole, ()), (whole, (words[0],)),
        (f"{whole}-{chapter}:{verse + 1}", ()),
    ):
        plain, reading = _read(riwayah, {}, ref, stops)
        rows = [
            row for row in plain.variant_occurrences()
            if row["variant_id"] == variant
        ]
        if any(row["active"] for row in rows):
            continue
        tried += 1
        assert _read(riwayah, {variant: option}, ref, stops)[1] == reading
    assert tried


@pytest.mark.parametrize(("variant", "ref"), (
    ("hamza_arayta", "96:9:1"), ("hamza_dhat_fath", "5:118:7"),
    ("hamza_dhat_fath", "21:62:2"), ("raa_damma", "2:53:17"),
))
def test_a_choice_a_stop_settles_is_not_offered_there(variant, ref):
    phonemizer = Phonemizer(riwayah="warsh")
    chapter, verse, word = map(int, ref.split(":"))
    joined = phonemizer.analyse(f"{ref}-{chapter}:{verse}:{word + 1}")

    def offered(result) -> bool:
        return any(
            row["active"] for row in result.variant_occurrences()
            if row["variant_id"] == variant and row["anchor_word_id"] == 0
        )

    assert offered(joined)
    assert not offered(phonemizer.analyse(ref, stop_refs=(ref,)))


# Warsh: تَعْتَذِرُواْۖ
# Warsh: خَسِرُوٓاْ
@pytest.mark.parametrize("ref", ("9:66:2", "42:42:17"))
def test_a_damma_the_stop_keeps_keeps_its_choice(ref):
    light, heavy = (
        Phonemizer(riwayah="warsh", variants=variants).analyse(ref, stop_refs=(ref,))
        for variants in ({}, {"raa_damma": "heavy"})
    )
    assert light.phonemes() != heavy.phonemes()
    assert [
        row["active"] for row in light.variant_occurrences()
        if row["variant_id"] == "raa_damma"
    ] == [True]
