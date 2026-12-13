"""Verify the bounded portfolio cohort without changing H1 replay."""

from datetime import UTC, date, datetime
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from test_limitless_snapshot_reader import RUN_ID, build_archive

from tcg_intelligence.adapters.card_sampling import Event, Pilot, observe_event
from tcg_intelligence.adapters.limitless import load_acquisition
from tcg_intelligence.metrics.adoption import AdoptionQuery, query_adoption
from tcg_intelligence.normalization.limitless import normalize_acquisition
from tcg_intelligence.normalization.workflow import validate_references
from tcg_intelligence.validation.portfolio import select_top64

NOW = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize(("size", "retained"), [(12, 12), (64, 64), (90, 64)])
def test_selects_reported_rank_in_unordered_standings(size: int, retained: int) -> None:
    rows = [{"placing": rank} for rank in range(size, 0, -1)]
    selected = select_top64(rows)
    assert [rows[i]["placing"] for i in selected.positions] == list(range(1, retained + 1))
    assert selected.counts()["excluded_standings"] == size - retained


def test_conflicting_placements_are_excluded_without_using_identity() -> None:
    rows = [
        {},
        {"placing": None},
        {"placing": True},
        {"placing": "2"},
        {"placing": 2.0},
        {"placing": 0},
        {"placing": 65},
        {"placing": 1, "player": "private"},
        {"placing": 1, "player": "other"},
        {"placing": 64},
    ]
    selected = select_top64(rows)
    assert selected.positions == (9,)
    assert selected.collisions == {1: 2}
    assert selected.counts() == {
        "observed_standings": 10,
        "qualifying_top64": 1,
        "excluded_standings": 9,
        "missing_placements": 2,
        "invalid_placements": 3,
        "out_of_range_placements": 2,
        "duplicate_placement_groups": 1,
        "conflicting_placement_rows": 2,
    }


def _deck() -> dict:
    return {
        "pokemon": [{"set": "TEST", "number": "001", "name": "Synthetic", "count": 60}],
        "trainer": [],
        "energy": [],
    }


def test_portfolio_observation_does_not_replace_missing_or_invalid_lists() -> None:
    api = Mock()
    api.details.return_value = {
        "id": "test",
        "game": "PTCG",
        "format": "STANDARD",
        "date": NOW.isoformat(),
        "isOnline": True,
        "players": 68,
    }
    api.standings_with_digest.return_value = (
        [
            {"placing": 65, "decklist": _deck()},
            {"placing": 1, "player": "private"},
            {"placing": 64, "decklist": {}},
            {"placing": 3, "decklist": _deck()},
        ],
        "evidence",
    )
    result = observe_event(api, Event("test", NOW), "run", top64=True)
    assert result["reported_participants"] == 68 and result["observed_standings"] == 4
    assert result["qualifying_top64"] == 3 and result["excluded_standings"] == 1
    assert result["available_top64_decklists"] == 2 and result["missing_decklists"] == 1
    assert result["ineligible_decklists"] == result["eligible_decks"] == 1
    assert result["decks"][0]["standing_position"] == 3
    assert result["completion_status"] == "unknown" and "private" not in repr(result)


def test_normalization_and_adoption_denominator_use_retained_cohort(tmp_path: Path) -> None:
    build_archive(
        tmp_path,
        standings=[
            {"placing": 65, "decklist": _deck()},
            {"placing": 1, "name": "private", "record": {"wins": 5}, "decklist": _deck()},
            {"placing": 2},
            {"placing": None},
        ],
    )
    archive = load_acquisition(tmp_path, RUN_ID)
    baseline = normalize_acquisition(archive, NOW)
    selected = normalize_acquisition(archive, NOW, top64=True)
    validate_references(selected)
    assert len(baseline.standings) == 4 and len(baseline.decks) == 2
    assert len(selected.standings) == 2 and len(selected.decks) == 1
    assert selected.tournaments[0].reported_participant_count == 4
    assert selected.tournaments[0].observed_standing_count == 2
    assert selected.tournaments[0].completion_status == "unknown"
    assert baseline.groups[0].id != selected.groups[0].id
    assert all(row.record is None and row.placement is None for row in selected.standings)
    assert len(normalize_acquisition(archive, NOW).standings) == 4

    db = Mock()
    db.standings.find.return_value = [selected.standings[0].bson_document()]
    db.standings.count_documents.return_value = len(selected.standings)
    db.decks.find.return_value = [d.bson_document() for d in selected.decks]
    db.deck_cards.find.return_value = [c.bson_document() for c in selected.deck_cards]
    group = {
        "_id": selected.groups[0].id,
        "ingestion_batch_id": "batch",
        "acquisition_run_id": RUN_ID,
        "provider": "limitless_play",
        "game": "PTCG",
        "completion_status": "unknown",
        "tournament": selected.tournaments[0].bson_document(),
        "evidence": {"standings": {"sha256": selected.groups[0].standings.sha256}},
    }
    with patch("tcg_intelligence.metrics.adoption.select_observations", return_value=[group]):
        for metric, number in (("C1-001", "001"), ("C2-002", None)):
            report = query_adoption(
                db,
                AdoptionQuery(
                    metric, NOW.date(), date(2026, 1, 2), set_code="TEST", collector_number=number
                ),
                acquisition_id=RUN_ID,
                portfolio_coverage=selected.portfolio_coverage,
            )
            period = report["periods"][0]
            row = period["results"][0]
            assert row["denominator"] == row["numerator"] == 1
            assert period["portfolio_coverage"]["observed_standings"] == 4
            assert period["portfolio_coverage"]["qualifying_top64"] == 2


def test_portfolio_window_and_caps_are_explicit() -> None:
    plan = Pilot.portfolio(date(2026, 12, 7))
    assert plan.start == date(2026, 9, 7)
    assert (plan.weekly, plan.maximum, plan.seed) == (5, 65, 2026)
    with pytest.raises(ValueError, match="Monday"):
        Pilot.portfolio(date(2026, 12, 8))
