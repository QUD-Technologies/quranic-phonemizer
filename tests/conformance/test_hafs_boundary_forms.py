"""Hafs words whose sound appears only when a reading starts, stops, or joins."""
from __future__ import annotations

import pytest

from quranic_phonemizer import Phonemizer

ITTAQU = (
    "2:278:4", "3:102:4", "4:1:3", "4:131:17", "5:35:4", "5:112:17",
    "9:119:4", "22:1:3", "31:33:3", "33:70:4", "36:45:4", "39:10:5",
    "57:28:4", "59:18:4",
)

YUHYI = (
    "2:73:5", "2:260:7", "3:49:27", "22:6:7", "30:19:9", "30:50:7",
    "30:50:13", "36:12:3", "36:78:8", "41:39:16", "42:9:10", "57:17:4",
)

AL_AYKAH = ("26:176:3", "38:13:5")

LAM_AL_AMR = {
    "22:15:16": "l i j a q Q tˤ a ʕ",
    "22:29:2": "l i j a q Q dˤ u:",
}


@pytest.fixture(scope="module")
def reader():
    return Phonemizer()


def _read(reader, ref, **stops):
    return " ".join(reader.analyse(ref, **stops).phonemes())


def _cells(reader, ref):
    word = reader.analyse(ref).cells(spelling="transformed").words[0]
    return [(column.text, column.status.value) for column in word.columns]


@pytest.mark.parametrize("ref", ITTAQU)
def test_ittaqu_starts_on_a_kasra(reader, ref):
    assert _read(reader, ref) == "ʔ i tt a q u:"


def test_the_passive_uttubiu_starts_on_a_damma(reader):
    assert _read(reader, "2:166:4") == "ʔ u tt u b i ʕ u:"


@pytest.mark.parametrize("ref", YUHYI)
def test_the_second_yaa_of_yuhyi_returns_at_a_stop(reader, ref):
    assert reader.analyse(ref).phonemes()[-3:] == ("ħ", "j", "i:")


def test_the_second_yaa_of_yuhyi_is_shortened_in_a_join(reader):
    assert _read(reader, "30:50:7-30:50:8", stop_refs=()) == "j u ħ j i l ʔ a rˤ dˤ"


def test_the_divine_lam_is_heavy_after_the_openings_fatha(reader):
    assert "i: m a lˤlˤ aˤ: h u" in _read(reader, "3:1-3:2", stop_refs=())


def test_a_tanween_kasra_keeps_the_divine_lam_light(reader):
    joined = _read(reader, "112:1:4-112:2:1", stop_refs=())
    assert joined == "ʔ a ħ a d u n i ll a: h"


@pytest.mark.parametrize("ref", AL_AYKAH)
def test_al_aykah_starts_on_its_unwritten_hamza(reader, ref):
    assert _read(reader, ref) == "ʔ a l ʔ a j k a h"
    assert _cells(reader, ref)[:3] == [
        ("أ", "inserted"), ("\u064e", "inserted"), ("لْ", "present"),
    ]


def test_al_aykah_joined_has_no_hamza(reader):
    joined = _read(reader, "26:176:2-26:176:3", stop_refs=())
    assert joined == "ʔ a sˤ ħ a: b u l ʔ a j k a h"


@pytest.mark.parametrize("ref", LAM_AL_AMR)
def test_the_sakin_lam_starts_on_its_kasra(reader, ref):
    assert _read(reader, ref) == LAM_AL_AMR[ref]
    assert _cells(reader, ref)[:2] == [("ل", "present"), ("\u0650", "replaced")]


def test_the_sakin_lam_stays_sakin_in_a_join(reader):
    joined = _read(reader, "22:29:1-22:29:2", stop_refs=())
    assert joined == "θ u m̃ a l j a q Q dˤ u:"
