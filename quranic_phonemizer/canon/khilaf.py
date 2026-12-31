"""Khilaf choices that change the canonical Score."""
from __future__ import annotations

from dataclasses import dataclass

from ..model.address import KhilafId, Location
from ..model.canon import Annotation, CanonLetter, Nucleus, Onset, Quality, SlotOrigin
from ..model.inscription import SlotFact
from ..orthography.adapter import Reading
from .draft import _Draft
from .passes import word_spans


@dataclass(frozen=True, slots=True)
class ValueSite:
    """A word one of whose letters, or its vowel, a selector decides."""

    khilaf: KhilafId
    location: Location
    index: int
    options: dict[str, Quality] | dict[str, CanonLetter]
    default: str


@dataclass(frozen=True, slots=True)
class MaddSite:
    khilaf: KhilafId
    locations: frozenset[Location]
    default: str


@dataclass(frozen=True, slots=True)
class SpecialSite:
    khilaf: KhilafId
    location: Location
    default: str


@dataclass(frozen=True, slots=True)
class CanonicalKhilaf:
    vowels: tuple[ValueSite, ...] = ()
    letters: tuple[ValueSite, ...] = ()
    madd: MaddSite | None = None
    tamanna: SpecialSite | None = None
    salasila: SpecialSite | None = None
    sakt: tuple[SpecialSite, ...] = ()


def apply_canonical_khilaf(khilaf: CanonicalKhilaf):
    """Build the pass that applies every Score-changing choice."""

    def apply(reading: Reading, drafts, lexicon, scribe, selection) -> None:
        del lexicon
        spans = word_spans(reading, drafts)
        for word, (location, span) in enumerate(zip(reading.words, spans)):
            if not span:
                continue
            _apply_vowel(khilaf.vowels, location, span, selection)
            _apply_letter(khilaf.letters, location, span, selection)
            _apply_madd(
                khilaf.madd, location, span, drafts, reading, scribe, selection
            )
            _apply_tamanna(
                khilaf.tamanna, location, span, drafts, scribe, selection
            )
            _apply_salasila(khilaf.salasila, location, span, selection)
            following = spans[word + 1] if word + 1 < len(spans) else ()
            _apply_sakt(
                khilaf.sakt, location, span, following, drafts, reading,
                scribe, selection,
            )

    return apply


def _choice(site, location, selection) -> str:
    return selection.chosen_at(site.khilaf, location) or site.default


def _apply_tamanna(site, location, span, drafts, scribe, selection) -> None:
    if (
        site is None or location != site.location
        or _choice(site, location, selection) == "ishmam"
    ):
        return
    noon = next(draft for draft in span if draft.letter is CanonLetter.NOON)
    host = span[span.index(noon) - 1]
    host.annotations -= {Annotation.ISHMAM}
    noon.onset = Onset.PLAIN
    reduced = _Draft(
        letter=CanonLetter.NOON,
        onset=Onset.PLAIN,
        nucleus=Nucleus.short(Quality.U),
        origin=SlotOrigin.SPELLED,
        cluster=noon.cluster,
        onset_declared=True,
        nucleus_declared=True,
    )
    letter_offsets = scribe.evidence_offsets(noon, SlotFact.LETTER)
    mark_offsets = scribe.evidence_offsets(host, SlotFact.TAJWEED_MARK)
    for offset in mark_offsets:
        scribe.withdraw_evidence(offset, host, SlotFact.TAJWEED_MARK)
    for offset in letter_offsets[:1]:
        scribe.evidence(offset, reduced, SlotFact.LETTER)
    for offset in (mark_offsets or letter_offsets)[:1]:
        scribe.evidence(offset, reduced, SlotFact.VOWEL_QUALITY)
    drafts.insert(drafts.index(noon), reduced)


def _apply_salasila(site, location, span, selection) -> None:
    if site is None or location != site.location:
        return
    if _choice(site, location, selection) == "ithbat":
        span[-1].nucleus = Nucleus.pausal_long(Quality.A)


def _apply_sakt(
    sites, location, span, following, drafts, reading, scribe, selection,
) -> None:
    site = next((item for item in sites if item.location == location), None)
    if site is not None:
        choice = _choice(site, location, selection)
        host = next(
            draft for draft in reversed(span)
            if draft.origin is not SlotOrigin.NUNATION
        )
        for draft in span:
            draft.sakt_after = False
        host.sakt_after = choice == "sakt"
        if (
            choice == "sakt"
            and following
            and following[0].letter is host.letter
            and following[0].onset is Onset.GEMINATE
        ):
            # A script that writes the idgham face geminates the next word's
            # onset; the sakt face reads that letter plain.
            following[0].onset = Onset.PLAIN
        if site.khilaf == KhilafId.IWAJA_QAYYIMA and choice == "sakt":
            nunation = [
                draft for draft in span if draft.origin is SlotOrigin.NUNATION
            ]
            if nunation:
                host.nucleus = Nucleus.long(Quality.A)
                scribe.withdraw(nunation)
                for draft in nunation:
                    drafts.remove(draft)
        if site.khilaf == KhilafId.IWAJA_QAYYIMA and choice == "idraj":
            host.nucleus = Nucleus.pausal_long(Quality.A)
            if any(draft.origin is SlotOrigin.NUNATION for draft in span):
                return
            noon = _Draft(
                letter=CanonLetter.NOON,
                onset=Onset.PLAIN,
                nucleus=Nucleus.silent(),
                origin=SlotOrigin.NUNATION,
                cluster=host.cluster,
                onset_declared=True,
                nucleus_declared=True,
            )
            offsets = scribe.evidence_offsets(host, SlotFact.SAKT)
            for offset in offsets:
                scribe.withdraw_evidence(offset, host, SlotFact.SAKT)
                scribe.evidence(offset, noon, SlotFact.LETTER)
            mark = next(
                (
                    mark
                    for cluster in reading.clusters
                    for mark in cluster.marks
                    if mark.char in {"ۜ", "ۣ"}
                ),
                None,
            )
            source_offset = (
                mark.offset if mark is not None
                else reading.clusters[host.cluster].offset
            )
            scribe.evidence(source_offset, noon, SlotFact.LETTER)
            drafts.insert(drafts.index(host) + 1, noon)


def _value_at(sites, location, selection):
    """The letter a selector decides at this word, and what it makes of it."""
    site = next((item for item in sites if item.location == location), None)
    if site is None:
        return None
    chosen = _choice(site, location, selection)
    return site.index, _chosen(site.khilaf, chosen, site.options)


def _apply_vowel(sites, location, span, selection) -> None:
    if (found := _value_at(sites, location, selection)) is not None:
        index, quality = found
        span[index].nucleus = span[index].nucleus.with_quality(quality)


def _apply_letter(sites, location, span, selection) -> None:
    if (found := _value_at(sites, location, selection)) is not None:
        index, letter = found
        span[index].letter = letter


def _apply_madd(site, location, span, drafts, reading, scribe, selection) -> None:
    if site is None or location not in site.locations:
        return
    chosen = _choice(site, location, selection)
    if chosen == "ibdal":
        return
    if chosen != "tashil":
        _invalid(site.khilaf, chosen, ("ibdal", "tashil"))
    first = span[0]
    length_offsets = scribe.evidence_offsets(first, SlotFact.VOWEL_LENGTH)
    quality_offsets = scribe.evidence_offsets(first, SlotFact.VOWEL_QUALITY)
    cluster, source_offset = _tashil_source(
        reading, first, length_offsets, quality_offsets
    )
    first.nucleus = Nucleus.short(Quality.A)
    eased = _Draft(
        letter=CanonLetter.HAMZA,
        onset=Onset.TASHIL,
        nucleus=Nucleus.short(Quality.A),
        origin=SlotOrigin.WRITTEN,
        cluster=cluster,
        onset_declared=True,
        nucleus_declared=True,
    )
    drafts.insert(drafts.index(first) + 1, eased)
    for offset in length_offsets:
        scribe.withdraw_evidence(offset, first, SlotFact.VOWEL_LENGTH)
    if not quality_offsets and length_offsets:
        scribe.evidence(length_offsets[0], first, SlotFact.VOWEL_QUALITY)
        for offset in length_offsets[1:]:
            if offset != source_offset:
                scribe.decoration(offset, first)
    scribe.evidence(source_offset, eased, SlotFact.LETTER)


def _tashil_source(
    reading, first, length_offsets, quality_offsets,
) -> tuple[int, int]:
    """Locate the written second hamza, including compact script forms."""
    own_offset = (
        length_offsets[0]
        if length_offsets
        else quality_offsets[0]
        if quality_offsets
        else reading.clusters[first.cluster].offset
    )
    following = first.cluster + 1
    if following >= len(reading.clusters):
        return first.cluster, own_offset
    cluster = reading.clusters[following]
    if (
        cluster.word == reading.clusters[first.cluster].word
        and cluster.seat
    ):
        return following, cluster.offset
    return first.cluster, own_offset


def _chosen(khilaf, chosen, options):
    try:
        return options[chosen]
    except KeyError:
        _invalid(khilaf, chosen, options)


def _invalid(khilaf, chosen, options) -> None:
    raise ValueError(
        f"{khilaf.value}: {chosen!r} is not an option; expected one of "
        f"{sorted(options)}"
    )
