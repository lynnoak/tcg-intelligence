"""Check production adoption against hand-counted and independent synthetic fixtures."""

from datetime import UTC, date, datetime
from unittest.mock import Mock, patch

import pytest

from tcg_intelligence.adapters.card_clients import SourceReadError
from tcg_intelligence.adapters.card_sampling import Event, ListingPlan, Pilot, PilotCheckpoint
from tcg_intelligence.metrics.adoption import METRICS, AdoptionQuery, query_adoption
from tcg_intelligence.metrics.examples import EXPECTED, python_reference

START, END = date(2026, 1, 1), date(2026, 1, 16)


def _group(key: str, day: int = 2, *, mode: str = "online", fmt: str = "STANDARD") -> dict:
    return {
        "_id": key,
        "ingestion_batch_id": "batch",
        "acquisition_run_id": "run",
        "provider": "limitless_play",
        "game": "PTCG",
        "completion_status": "unknown",
        "tournament": {
            "scheduled_start_at": datetime(2026, 1, day, tzinfo=UTC),
            "event_mode": mode,
            "format_id": fmt,
        },
    }


def _deck(key: str) -> dict:
    return {
        "_id": key,
        "standing_id": key,
        "structural_status": "valid",
        "quantity_completeness": "complete",
        "size_status": "expected",
        "expected_size": 60,
    }


def _card(deck: str, code: str | None, number: str | None, count: int) -> dict:
    return {
        "deck_id": deck,
        "set_code": code,
        "collector_number": number,
        "quantity": count,
        "name": "Same name",
        "source_printing_id": None,
    }


@pytest.fixture
def database() -> Mock:
    fixture = Mock()
    fixture.standings.find.return_value = [{"_id": "a"}, {"_id": "b"}, {"_id": "invalid"}]
    fixture.standings.count_documents.return_value = 4
    fixture.decks.find.return_value = [
        _deck("a"),
        _deck("b"),
        {**_deck("invalid"), "size_status": "unexpected"},
    ]
    fixture.deck_cards.find.return_value = [
        _card("a", "TEST", "001", 4),
        _card("a", "TEST", "001", 2),
        _card("a", "TEST", "002", 4),
        _card("a", "OTHER", "010", 50),
        _card("b", "OTHER", "010", 60),
        _card("invalid", "TEST", "001", 59),
    ]
    return fixture


def _query(database: Mock, metric: str, **filters: object) -> dict:
    return query_adoption(database, AdoptionQuery(metric, START, END, **filters))


def test_six_metrics_match_reference_and_hand_counts(database: Mock) -> None:
    assert python_reference() == EXPECTED
    expected = {key: EXPECTED[key] for key in ("C1-001", "C1-002", "C2-001", "C2-002")}
    expected.update({"C1-003": (6, 1), "ADOPT-02": (10, 10)})
    with patch(
        "tcg_intelligence.metrics.adoption.select_observations", return_value=[_group("latest")]
    ):
        for key in METRICS:
            result = _query(
                database,
                key,
                set_code="TEST",
                **({"collector_number": "001"} if key.startswith("C1-") else {}),
            )["periods"][0]
            row = result["results"][0]
            assert (row["numerator"], row["denominator"]) == expected[key]
            assert result["sample"]["eligible_decks"] == 2
            assert result["sample"]["decklist_coverage"] == 0.75
            assert result["sample"]["unavailable_decklists"] == 1
            assert result["sample"]["available_but_ineligible"] == 1
            assert result["sample"]["completion_status"] == {"unknown": 1}


def test_shares_penetration_and_distinct_printings(database: Mock) -> None:
    with patch(
        "tcg_intelligence.metrics.adoption.select_observations", return_value=[_group("latest")]
    ):
        penetration = _query(database, "C2-002")["periods"][0]["results"]
        share = _query(database, "C2-001")["periods"][0]["results"]
        cards = _query(database, "C1-002", set_code="TEST")["periods"][0]["results"]
    assert sum(row["value"] for row in penetration) == 1.5
    assert sum(row["value"] for row in share) == pytest.approx(1.0)
    assert [(row["collector_number"], row["value"]) for row in cards] == [("001", 6), ("002", 4)]


def test_empty_period_and_zero_are_distinct(database: Mock) -> None:
    with patch(
        "tcg_intelligence.metrics.adoption.select_observations", return_value=[_group("latest")]
    ):
        args = {"set_code": "TEST", "collector_number": "999", "period": "week"}
        series = _query(database, "C1-001", **args)["periods"]
        mean = _query(database, "C1-003", **args)["periods"][0]["results"][0]
    assert [row["results"][0]["value"] for row in series] == [0, None, None]
    assert mean["denominator"] == 0 and mean["value"] is None


def test_filters_and_publication_scope(database: Mock) -> None:
    groups = [
        _group("latest"),
        _group("wrong-mode", mode="in_person"),
        _group("wrong-format", fmt="EXPANDED"),
        _group("boundary", day=16),
    ]
    with patch(
        "tcg_intelligence.metrics.adoption.select_observations", return_value=groups
    ) as select:
        rows = _query(database, "C2-001", period="month", top=1)["periods"]
    select.assert_called_once_with(database, as_of=None)
    assert rows[0]["evidence"][0]["observation_group_id"] == "latest"
    assert rows[0]["sample"]["events"] == len(rows[0]["results"]) == 1
    assert database.deck_cards.find.call_args.args[0] == {
        "observation_group_id": "latest",
        "ingestion_batch_id": "batch",
    }


def test_attribution_denominators_are_independent(database: Mock) -> None:
    database.deck_cards.find.return_value[-2] = _card("b", "OTHER", None, 60)
    with patch(
        "tcg_intelligence.metrics.adoption.select_observations", return_value=[_group("latest")]
    ):
        card = _query(database, "C1-001", set_code="TEST", collector_number="001")["periods"][0][
            "results"
        ][0]
        penetration = _query(database, "C2-002", set_code="TEST")["periods"][0]["results"][0]
        set_share = _query(database, "C2-001", set_code="TEST")["periods"][0]["results"][0]
    assert (card["denominator"], penetration["denominator"], set_share["denominator"]) == (
        1,
        2,
        120,
    )


def test_top_five_excludes_sixth_printing(database: Mock) -> None:
    database.deck_cards.find.return_value = [
        _card("a", "TEST", str(n), amount) for n, amount in enumerate((20, 15, 10, 8, 6, 1))
    ]
    with patch(
        "tcg_intelligence.metrics.adoption.select_observations", return_value=[_group("latest")]
    ):
        row = _query(database, "ADOPT-02", set_code="TEST")["periods"][0]["results"][0]
    assert (row["numerator"], row["denominator"]) == (59, 60)


def test_mini_checkpoint_keeps_terminal_outcomes_without_replacement() -> None:
    pilot = Pilot.mini(date(2026, 1, 26))
    assert (pilot.start, pilot.weekly, pilot.maximum, pilot.seed) == (
        date(2025, 12, 29),
        10,
        40,
        2026,
    )
    with pytest.raises(ValueError, match="Monday"):
        Pilot.mini(date(2026, 1, 25))
    plan = ListingPlan(pilot)
    with pytest.raises(ValueError, match="Complete"):
        PilotCheckpoint.from_plan(plan)
    plans = tuple(Event(key, datetime(2026, 1, 5, tzinfo=UTC)) for key in ("first", "second"))
    checkpoint = PilotCheckpoint(plans)
    with patch(
        "tcg_intelligence.adapters.card_sampling.observe_event",
        side_effect=[{"outcome": "in_person"}, SourceReadError("Interrupted.")],
    ) as observe:
        with pytest.raises(SourceReadError):
            checkpoint.observe(Mock(), "run")
        assert observe.call_count == 2
    with patch(
        "tcg_intelligence.adapters.card_sampling.observe_event",
        return_value={
            "outcome": "observed",
            "eligible_decks": 3,
            "missing_decklists": 2,
            "decks": ["discard"],
        },
    ) as observe:
        checkpoint.observe(Mock(), "run")
        assert observe.call_count == 1 and observe.call_args.args[1] == plans[1]
    assert checkpoint.weekly_summary()["2026-01-05"]["in_person"] == 1
    assert checkpoint.weekly_summary()["2026-01-05"]["eligible_decks"] == 3
    assert "decks" not in checkpoint.outcomes["second"]
