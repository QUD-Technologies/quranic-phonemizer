"""The final glide a stop turns into its vowel's length."""
from __future__ import annotations

from dataclasses import dataclass

from ..engine.neighbourhood import Neighbourhood
from ..engine.plan import MergeInto, Phase, Plan, Realize, Verdict, mint
from ..model.address import BoundaryPlan, SlotId
from ..model.canon import CanonLetter as L
from ..model.canon import Onset, Quality, Rule, Slot
from ..model.performance import Aspect, Occurrence, Vowel

#: Which glide lengthens which vowel.
GLIDE_OF = {Quality.U: L.WAW, Quality.I: L.YA}


def _lengthened(
    near: Neighbourhood, plan: Plan, at: SlotId, boundaries: BoundaryPlan,
) -> Slot | None:
    """The letter whose vowel the word's final glide lengthens at a stop."""
    slot, word = near.slot(at), near.word_of(at)
    if slot is None or word is None or not boundaries.stopped_on(word):
        return None
    slots = near.score.words[word].slots
    if not slots or slots[-1].id != at:
        return None
    if plan.merged_away(at, Aspect.CONSONANT):
        # A glide the stop removed outright lengthens nothing.
        return None
    if slot.onset is Onset.GEMINATE:
        # A doubled glide is a consonant -- `ٱلْعَلِىُّ` ends `-iyy`, not `-ii`.
        return None
    if slot.nucleus.sounds_long:
        # A glide the stop cannot strip still carries its own vowel, so it
        # is a consonant: `نَسِيَا` ends `-iyaa`, not `-iiaa`.
        return None
    before = near.before(at)
    if before is None or not before.nucleus.is_short:
        return None
    if plan.merged_away(before.id, Aspect.VOWEL):
        # An earlier face silenced that vowel, so nothing lengthens.
        return None
    if GLIDE_OF.get(before.nucleus.quality) is not slot.letter:
        return None
    return before


@dataclass(frozen=True, slots=True)
class PausalGlide:
    badal_is_effective: bool = False
    """After a hamza the length is badal, as in `ءَابَآءِيَ`: the yaa's own
    vowel is the incidental one."""

    rule: Rule = Rule.MADD_TABII
    phase: Phase = Phase.LENGTH
    triggers: frozenset = frozenset({L.WAW, L.YA})
    emits: frozenset = frozenset({Rule.MADD_TABII, Rule.MADD_BADAL})

    def look(
        self, near: Neighbourhood, plan: Plan, at: SlotId,
        boundaries: BoundaryPlan,
    ) -> Verdict | None:
        before = _lengthened(near, plan, at, boundaries)
        if before is None:
            return None
        badal = self.badal_is_effective and before.letter is L.HAMZA
        rule = Rule.MADD_BADAL if badal else Rule.MADD_TABII
        return Verdict(
            Occurrence(mint(rule, at), rule, (at,)),
            (
                # The merged sound lets both halves share one occurrence.
                Realize(
                    before.id,
                    Aspect.VOWEL,
                    Vowel(before.nucleus.quality, long=True),
                ),
                MergeInto(at, Aspect.CONSONANT, before.id, Aspect.VOWEL),
            ),
        )


@dataclass(frozen=True, slots=True)
class PausalGlideBadal:
    """Names the same length badal after a hamza, beside its natural name. It
    is bound ahead of `PausalGlide`, which merges the glide away."""

    rule: Rule = Rule.MADD_BADAL
    phase: Phase = Phase.LENGTH
    triggers: frozenset = frozenset({L.WAW, L.YA})
    emits: frozenset = frozenset({Rule.MADD_BADAL})

    def look(
        self, near: Neighbourhood, plan: Plan, at: SlotId,
        boundaries: BoundaryPlan,
    ) -> Verdict | None:
        before = _lengthened(near, plan, at, boundaries)
        if before is None or before.letter is not L.HAMZA:
            return None
        return Verdict(
            Occurrence(mint(self.rule, before.id), self.rule, (before.id,)), ()
        )


__all__ = ["GLIDE_OF", "PausalGlide", "PausalGlideBadal"]
