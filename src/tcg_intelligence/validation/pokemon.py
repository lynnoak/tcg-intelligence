"""Pokémon deck checks backed by the observed H1 contract."""

from dataclasses import dataclass
from typing import Any, Literal

from tcg_intelligence.models.common import BSON_INT_MAX

CATEGORIES = frozenset({"pokemon", "trainer", "energy"})


@dataclass(frozen=True, slots=True)
class DeckCheck:
    structure: Literal["empty", "invalid", "valid"]
    expected_size: int | None
    unknown_categories: tuple[str, ...]


def check_deck(game: str, format_id: str | None, node: Any) -> DeckCheck:
    """Assess category structure and select the supported expected-size rule."""
    expected = 60 if (game, format_id) == ("PTCG", "STANDARD") else None
    if not isinstance(node, dict):
        return DeckCheck("invalid", expected, ())
    unexpected = tuple(sorted(node.keys() - CATEGORIES)) if game == "PTCG" else ()
    if not node:
        return DeckCheck("empty", expected, unexpected)
    if (game == "PTCG" and not CATEGORIES.issubset(node)) or any(
        not isinstance(entries, list) or any(not isinstance(entry, dict) for entry in entries)
        for entries in node.values()
    ):
        return DeckCheck("invalid", expected, unexpected)
    structure = "valid" if any(node.values()) else "empty"
    return DeckCheck(structure, expected, unexpected)


def valid_quantity(value: Any) -> bool:
    """Accept positive native integers that are representable in BSON."""
    return type(value) is int and 0 < value <= BSON_INT_MAX
