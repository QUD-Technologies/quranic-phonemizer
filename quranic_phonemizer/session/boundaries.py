"""The public `stop_signs`/`stop_refs` pair, resolved against one reading.

`engine.boundary_plan.plan_from_request` already does the matching; this is
the one call site that hands it the assembled request's own words.
"""
from __future__ import annotations

from collections.abc import Collection, Sequence

from ..engine.boundary_plan import plan_from_request
from ..model.address import BoundaryPlan, Junction, Location, VariantSelection
from ..model.canon import Score
from ..model.inscription import StopAdvice


def resolve_boundaries(
    advice: Sequence[StopAdvice | None],
    locations: Sequence[Location],
    score: Score,
    *,
    stop_signs: Sequence[str] = (),
    stop_refs: Sequence[str] = (),
    verse_ends: Collection[Location] = (),
) -> BoundaryPlan:
    return plan_from_request(
        advice, locations, stop_signs, stop_refs,
        score=score, verse_ends=verse_ends,
    )


def mute_choices(
    khilaf,
    locations: Sequence[Location],
    boundaries: BoundaryPlan,
    selection: VariantSelection,
) -> VariantSelection:
    """The selection with each word muted where these boundaries leave its
    choice nothing to decide, so that word reads as it does unasked.

    A sakt dispute muted everywhere is not selected at all: it exists only at
    a continuing junction.
    """
    joined = [
        False,
        *(boundaries.after(at) in {Junction.JOIN, Junction.SAKT}
          for at in range(len(locations))),
    ]
    index = {location: at for at, location in enumerate(locations)}
    sakt = {site.khilaf for site in khilaf.canonical.sakt}
    muted, dropped = set(), set()
    for option in selection.options:
        definition = khilaf.definition(option.khilaf)
        if option.name == definition.default:
            continue
        live: dict[Location, bool] = {}
        for place in definition.places:
            at = index.get(place.location)
            if at is not None:
                live[place.location] = live.get(place.location, False) or place.live(
                    joined[at], joined[at + 1]
                )
        if option.khilaf in sakt and live and not any(live.values()):
            dropped.add(option)
        else:
            muted |= {(option.khilaf, word) for word, one in live.items() if not one}
    return VariantSelection(
        tuple(option for option in selection.options if option not in dropped),
        frozenset(muted),
    )


__all__ = ["mute_choices", "resolve_boundaries"]
