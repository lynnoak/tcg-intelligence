"""Verify fixed reference semantics without Docker, data files or live MongoDB."""

from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from tcg_intelligence.metrics.examples import EXPECTED, example_result, python_reference
from tcg_intelligence.metrics.models import Result
from tcg_intelligence.storage.ingestion import select_observations


def test_independent_reference_matches_hand_checked_values() -> None:
    actual = python_reference()
    assert actual == EXPECTED
    assert actual["C1-001"] == (1, 2)  # two matching entries in the same deck
    assert actual["C1-002"] == (6, None)  # four same-name copies belong to a different printing
    assert actual["C2-001"] == (10, 120)
    assert actual["C2-002"] == (1, 2)
    assert actual["C8-001"] == (2, 4)


@pytest.mark.parametrize(
    ("groups", "denominator", "missing", "status", "value"),
    [
        (0, 0, False, "empty_cohort", None),
        (1, 0, False, "zero_denominator", None),
        (1, 2, False, "available", 0.0),
        (1, 2, True, "missing_data", None),
    ],
)
def test_result_distinguishes_empty_zero_and_missing(
    groups: int, denominator: int, missing: bool, status: str, value: float | None
) -> None:
    result = example_result(
        "C1-001",
        (0, denominator),
        coverage={"selected_groups": groups},
        evidence="fixture",
        warnings=["Observed only."],
        missing=missing,
    )
    assert (result.status, result.value) == (status, value)
    assert result.filters["collector_number"] == "001"
    assert result.evidence == ["fixture"] and result.warnings == ["Observed only."]
    with pytest.raises(ValidationError):
        Result.model_validate({**result.model_dump(), "status": "access_restricted", "value": 0.0})


def test_observation_selection_uses_published_verified_groups_only() -> None:
    database = MagicMock()
    database.ingestion_runs.find.return_value = [{"_id": "published"}]
    database.tournament_observations.find.return_value.sort.return_value = [
        {
            "_id": "new",
            "tournament_id": "event",
            "completion_status": "unknown",
            "observed_at": datetime(2026, 1, 2, tzinfo=UTC),
        },
        {
            "_id": "old",
            "tournament_id": "event",
            "completion_status": "unknown",
            "observed_at": datetime(2026, 1, 1, tzinfo=UTC),
        },
    ]
    chosen = select_observations(database)
    assert [group["_id"] for group in chosen] == ["new"]
    assert not [group for group in chosen if group["completion_status"] == "completed"]
    assert database.tournament_observations.find.call_args.args[0] == {
        "ingestion_batch_id": {"$in": ["published"]},
        "verification_status": "verified",
    }
