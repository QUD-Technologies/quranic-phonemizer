"""The shipped riwayah packages, registered once. Adding a riwayah is one
row here plus its package directory."""
from __future__ import annotations

from ..engine.classifier import RuleSet
from ..model.address import KhilafId, Location, Riwayah, VariantSelection
from . import hafs, warsh

#: Every riwayah this build ships.
PACKAGES = {Riwayah.HAFS: hafs, Riwayah.WARSH: warsh}

#: `Riwayah` is the closed vocabulary the gates check against; a member with
#: no package here would pass them and fail late, so refuse to load instead.
if set(PACKAGES) != set(Riwayah):
    raise RuntimeError("every Riwayah member needs a package in PACKAGES")


def ruleset_for(riwayah: Riwayah) -> RuleSet:
    """The classifiers a riwayah binds, without loading its corpus."""
    return PACKAGES[riwayah].rules_for(riwayah)


def quality_fallbacks_for(riwayah: str | Riwayah) -> dict:
    """Return the notation fallbacks owned by one shipped riwayah."""
    return PACKAGES[Riwayah(riwayah)].QUALITY_FALLBACKS


def choice_at(
    riwayah: Riwayah, location: Location, point: KhilafId,
    selection: VariantSelection,
) -> str | None:
    """The option asked for, if this word is one the selector reaches."""
    definition = PACKAGES[riwayah].khilaf().variants.get(point)
    if definition is None or location not in definition.reached:
        return None
    return selection.chosen_at(point, location)


def choice_apart_at(
    riwayah: Riwayah, location: Location, selection: VariantSelection,
    previous: Location | None = None,
) -> tuple[KhilafId, str] | None:
    """The one choice that sets this word apart from its default reading, at
    the word itself or at its join with the one before."""
    apart = [
        (point, chosen)
        for point, definition in PACKAGES[riwayah].khilaf().variants.items()
        for at in definition.deciding(location, previous)
        if (chosen := selection.chosen_at(point, at))
        not in {None, definition.default}
    ]
    return apart[0] if len(apart) == 1 else None


__all__ = [
    "PACKAGES", "choice_apart_at", "choice_at", "hafs", "quality_fallbacks_for",
    "ruleset_for", "warsh",
]
