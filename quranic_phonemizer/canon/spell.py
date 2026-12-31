"""Muqattaat: letters that are named rather than read.

`الٓمٓ` is not a word - it is letters said by their names (`alif laam miim`),
expanded by a verse-level pass into ordinary slots.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..dataio import load_yaml, require_keys
from ..model.canon import ABJAD, CanonLetter, Nucleus, Quality, SlotOrigin
from ..model.inscription import SlotFact
from ..orthography.adapter import Reading
from .draft import _Draft, nucleus_fact
from .passes import word_spans

SCHEMA_VERSION = 1

#: Letter, then an optional vowel: lowercase short, uppercase long, absent
#: silent. The same notation the pausal lexemes are written in.
_QUALITY = {"a": Quality.A, "u": Quality.U, "i": Quality.I}

#: A vowel of the reading. Excludes the shadda, which can attest an
#: assimilation between two compact letter names.
HARAKAT = frozenset(
    {"fatha", "damma", "kasra", "fathatan", "dammatan", "kasratan", "sukun"}
)

_LETTER_OF = {glyph: name for name, glyph in ABJAD.items()}


class SpellingError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Muqattaat:
    """Which openings are named rather than read, and how each letter is
    called."""

    openings: frozenset[str]
    """Letter skeletons, in `ABJAD` glyphs."""

    by_letter: dict[CanonLetter, tuple[tuple[CanonLetter, object], ...]]

    def is_opening(self, skeleton: str) -> bool:
        return skeleton in self.openings

    def spell(self, letter: CanonLetter):
        return self.by_letter.get(letter)

    def named_by(self) -> dict[tuple, CanonLetter]:
        """The same table read backwards, so a writer can compact a run of
        spelled slots into the letter whose name they are."""
        return {spelt: named for named, spelt in self.by_letter.items()}


def load_muqattaat(path: Path) -> Muqattaat:
    data = load_yaml(path)
    require_keys(data, {"schema_version", "openings", "names"}, name=str(path))
    if data["schema_version"] != SCHEMA_VERSION:
        raise SpellingError(
            f"{path}: schema_version {data['schema_version']!r}, expected "
            f"{SCHEMA_VERSION}"
        )
    by_letter: dict[CanonLetter, tuple] = {}
    for glyph, spelled in data["names"].items():
        letter = _canon(glyph, path)
        by_letter[letter] = tuple(_parse(spelled, path))
    openings = frozenset(data["openings"])
    for skeleton in openings:
        for glyph in skeleton:
            _canon(glyph, path)
    return Muqattaat(openings, by_letter)


def _canon(glyph: str, path: Path) -> CanonLetter:
    name = _LETTER_OF.get(glyph)
    if name is None:
        raise SpellingError(
            f"{path}: {glyph!r} is not a canonical letter. Keys are `ABJAD` "
            f"glyphs, never a script's own scalars."
        )
    return CanonLetter(name)


def _parse(spelled: str, path: Path):
    index = 0
    while index < len(spelled):
        letter = _canon(spelled[index], path)
        index += 1
        if index < len(spelled) and spelled[index] in _QUALITY:
            yield letter, Nucleus.short(_QUALITY[spelled[index]])
            index += 1
        elif index < len(spelled) and spelled[index].lower() in _QUALITY:
            yield letter, Nucleus.long(_QUALITY[spelled[index].lower()])
            index += 1
        else:
            yield letter, Nucleus.silent()


def spell_muqattaat(names: Muqattaat, *, vocalized_compact: bool = False):
    """Build the pass. Bound by the riwayah like the other lexeme passes."""

    def apply(
        reading: Reading, drafts: list, lexicon, scribe, selection
    ) -> None:
        del lexicon, selection
        draft_spans = word_spans(reading, drafts)
        cluster_spans: list[list[tuple[int, object]]] = [
            [] for _ in reading.words
        ]
        for index, cluster in enumerate(reading.clusters):
            cluster_spans[cluster.word].append((index, cluster))
        for word, clusters in enumerate(cluster_spans):
            if not _is_muqattaat(
                clusters, names, vocalized_compact=vocalized_compact
            ):
                continue
            span = draft_spans[word]
            if not span:
                continue
            spelled = _spelled(clusters, names)
            if spelled is None:
                continue
            first = drafts.index(span[0])
            for draft in span:
                drafts.remove(draft)
            drafts[first:first] = spelled
            if scribe is not None:
                # The letter names replace the word's drafts, so the edges
                # drafting recorded into them are withdrawn, not orphaned.
                scribe.withdraw(span)
                # The compact grapheme evidences every slot its name expands
                # to, so `الٓمٓصٓ` gives three graphemes reaching seven slots,
                # keeping every slot traceable to a grapheme.
                for draft in spelled:
                    offset = reading.clusters[draft.cluster].offset
                    scribe.evidence(offset, draft, SlotFact.LETTER)
                    scribe.evidence(offset, draft, nucleus_fact(draft.nucleus))
                _keep_written_marks(reading, spelled, scribe)

    return apply


def _keep_written_marks(reading: Reading, spelled, scribe) -> None:
    """A haraka or a shadda on a compact letter states nothing its name does
    not, but it is still written on that letter."""
    named: dict[int, object] = {}
    for draft in spelled:
        named.setdefault(draft.cluster, draft)
    for cluster, draft in named.items():
        for mark in reading.clusters[cluster].marks:
            if mark.role in HARAKAT or mark.role == "shadda":
                scribe.decoration(mark.offset, draft)


def _is_muqattaat(
    clusters, names: Muqattaat, *, vocalized_compact: bool = False
) -> bool:
    """One of the closed named openings, read from its compact letters."""
    values = [cluster for _, cluster in clusters]
    if not values:
        return False
    if any(cluster.has(*HARAKAT) for cluster in values[:-1]):
        if not (
            vocalized_compact
            and any(
                cluster.has("madd", "inclination_witness")
                for cluster in values
            )
        ):
            return False
    skeleton = "".join(
        ABJAD[c.letter.value] for c in values if c.letter is not None
    )
    candidates = (
        (skeleton, "ا" + skeleton[1:])
        if skeleton.startswith("ء")
        else (skeleton,)
    )
    return any(names.is_opening(candidate) for candidate in candidates)


def _spelled(clusters, names: Muqattaat) -> list | None:
    """Spelled from the clusters, not the drafted slots: a derivation may
    have already absorbed a bare yaa into a neighboring long vowel there,
    but these letters are named, not read, so that absorption does not apply.
    """
    out: list[_Draft] = []
    run = 0
    for index, cluster in clusters:
        if cluster.letter is None:
            continue
        letters = names.spell(cluster.letter)
        if letters is None:
            # A bare word whose letter has no name is not muqattaat, so the
            # whole word is left alone rather than half-spelled.
            return None
        for letter, nucleus in letters:
            out.append(
                _Draft(
                    letter=letter,
                    nucleus=nucleus,
                    cluster=index,
                    origin=SlotOrigin.SPELLED,
                    spelling_run=run,
                    spelled_letter=cluster.letter,
                )
            )
        run += 1
    return out or None
