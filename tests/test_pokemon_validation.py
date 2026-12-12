"""Synthetic domain validation with explicit format applicability."""

import pytest

from tcg_intelligence.validation.pokemon import check_deck, valid_quantity


@pytest.mark.parametrize(
    ("game", "format_id", "size"),
    [
        ("PTCG", "STANDARD", 60),
        ("PTCG", "GLC", None),
        ("other", "STANDARD", None),
        ("PTCG", None, None),
    ],
)
def test_supported_size_rule(game: str, format_id: str | None, size: int | None) -> None:
    result = check_deck(game, format_id, {"pokemon": [{"count": 60}], "trainer": [], "energy": []})
    assert result.expected_size == size and result.structure == "valid"


def test_category_structure_and_unknown_group() -> None:
    assert check_deck("PTCG", "STANDARD", 12).structure == "invalid"
    assert check_deck("PTCG", "STANDARD", {}).structure == "empty"
    assert check_deck("PTCG", "STANDARD", {"pokemon": []}).structure == "invalid"
    checked = check_deck(
        "PTCG",
        "STANDARD",
        {
            "pokemon": [None],
            "trainer": [],
            "energy": [],
            "other": [],
        },
    )
    assert checked.structure == "invalid" and checked.unknown_categories == ("other",)


@pytest.mark.parametrize("value", [True, False, "1", 1.0, 0, -1, None])
def test_quantity_is_strict(value: object) -> None:
    assert not valid_quantity(value)
    assert valid_quantity(1)
