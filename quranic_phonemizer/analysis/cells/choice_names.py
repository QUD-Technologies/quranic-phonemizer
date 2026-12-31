"""The choice a word is read by, named on the cells it draws."""
from __future__ import annotations

from dataclasses import replace

from ...model.inscription import GlyphKind
from ...riwayat import choice_apart_at
from ...session import Session
from ..facts import AnalysisFacts
from ..inscription import InscriptionFacts
from .dtos import CellColumn, CellRole, CellStatus, CellWord

_HAMZA_GLYPHS = frozenset("ءأإؤئٕٔ")


def _choice_draws(
    column: CellColumn, facts: AnalysisFacts, insc: InscriptionFacts,
) -> bool:
    """A vowel sign no rule changes, or a hamza read as a length by no ibdal."""
    if (
        column.status is not CellStatus.REPLACED or column.variant_id is not None
        or not (column.owned_sound_ids or column.presented_sound_ids)
    ):
        return False
    written = [insc.glyphs[one.value] for one in column.source_character_ids]
    if column.role is CellRole.HARAKA:
        return (
            bool(written) and not column.rule_occurrence_ids
            and all(glyph.kind is not GlyphKind.TANWEEN for glyph in written)
        )
    return (
        column.role is CellRole.MADD
        and any(glyph.char in _HAMZA_GLYPHS for glyph in written)
        and not any(char in _HAMZA_GLYPHS for char in column.text)
        and not any(
            facts.occurrences[one.value].rule.value == "ibdal_hamza"
            for one in column.rule_occurrence_ids
        )
    )


def name_choices(
    words: tuple[CellWord, ...], session: Session,
    facts: AnalysisFacts, insc: InscriptionFacts,
) -> tuple[CellWord, ...]:
    """Name the choice on each written cell that it draws as another sign."""
    out = []
    for word in words:
        chosen = choice_apart_at(
            session.score.riwayah, session.locations[word.word_id.value],
            session.performance.selection,
        )
        out.append(word if chosen is None else replace(word, columns=tuple(
            replace(column, variant_id=chosen[0], variant_choice=chosen[1])
            if _choice_draws(column, facts, insc) else column
            for column in word.columns
        )))
    return tuple(out)


__all__ = ["name_choices"]
