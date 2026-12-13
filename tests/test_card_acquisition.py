"""Offline contracts for focused acquisition and deterministic enrichment."""

import json
from datetime import UTC, date, datetime
from unittest.mock import Mock

import httpx
import pytest

from tcg_intelligence.adapters.card_clients import (
    LimitlessPlay,
    RequestBudget,
    RequestBudgetError,
    SourceReadError,
    TCGdex,
)
from tcg_intelligence.adapters.card_matching import MAPPINGS, Printing, match_printings
from tcg_intelligence.adapters.card_sampling import Event, ListingPlan, Pilot, observe_event

TWM = MAPPINGS["TWM"]


def _catalog(*items: tuple[str, str]) -> dict:
    return {
        "id": "sv06",
        "name": TWM.name,
        "releaseDate": "2024-05-24",
        "cards": [
            {"id": f"sv06-{number}", "localId": number, "name": label} for number, label in items
        ],
    }


@pytest.mark.parametrize(
    ("source", "inventory", "expected"),
    [
        (Printing("014", ("A",)), [("014", "A")], "exact"),
        (Printing("14", ("A",)), [("014", "A")], "numeric-padding"),
        (Printing("14a", ("A",)), [("014a", "A")], "unmatched"),
        (Printing("014a", ("A",)), [("014a", "A")], "exact"),
        (Printing("١٤", ("A",)), [("014", "A")], "unmatched"),
        (Printing("14", ("B",)), [("014", "A")], "conflicting"),
        (Printing("14", ("A", "B")), [("014", "A")], "conflicting"),
        (Printing("14"), [("014", "A")], "unmatched"),
        (Printing("14", ("A",)), [("14", "B")], "conflicting"),
        (Printing("14", ("A",)), [("014", "A"), ("0014", "A")], "ambiguous"),
        (Printing("14", ("A",)), [("014", "A"), ("014", "A")], "ambiguous"),
    ],
)
def test_match_status(source: Printing, inventory: list[tuple[str, str]], expected: str) -> None:
    result = match_printings([source], TWM, _catalog(*inventory))[0]
    assert result.status == expected
    assert result.original_number == source.number
    assert bool(result.catalog_card_id) == (expected in {"exact", "numeric-padding"})


def test_source_collision_does_not_assign_two_rows_to_one_printing() -> None:
    matches = match_printings(
        [Printing("14", ("A",)), Printing("014", ("A",))], TWM, _catalog(("014", "A"))
    )
    assert [row.status for row in matches] == ["ambiguous", "exact"]


def test_http_retries_and_server_quota() -> None:
    responses = iter(
        [
            httpx.Response(503, headers={"Retry-After": "4"}),
            httpx.Response(200, json=[], headers={"RateLimit": '"policy"; r=0; t=12'}),
            httpx.Response(200, json=[]),
        ]
    )
    delays = []
    with httpx.Client(transport=httpx.MockTransport(lambda _: next(responses))) as http:
        budget = RequestBudget(http, maximum=3, timeout=3, sleep=delays.append)
        client = LimitlessPlay(budget)
        client.listings(1)
        client.listings(2)
        with pytest.raises(RequestBudgetError, match="budget"):
            client.listings(3)
    assert delays == [4, 12]
    assert [a.status for a in budget.attempts] == [503, 200, 200]


def test_denial_stops_provider_without_retries_or_leaking_response() -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(403, text="private-token"))
    with httpx.Client(transport=transport) as http:
        budget = RequestBudget(http, maximum=4, timeout=3)
        api = LimitlessPlay(budget)
        with pytest.raises(SourceReadError, match=r"^Limitless standings returned HTTP 403\.$"):
            api.standings("private-event")
        with pytest.raises(SourceReadError, match="access stopped"):
            api.listings(1)
        assert len(budget.attempts) == 1


def test_retry_limit_and_wait_bound() -> None:
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(429, headers={"Retry-After": "999"}))
    ) as http:
        budget = RequestBudget(http, maximum=4, timeout=3, retries=1, max_wait=20)
        with pytest.raises(RequestBudgetError, match="wait"):
            TCGdex(budget).sets()
        assert len(budget.attempts) == 1


def _listing(key: str, day: int) -> dict:
    return {"id": key, "game": "PTCG", "format": "STANDARD", "date": f"2026-01-{day:02}T00:00:00Z"}


def test_pagination_resume_and_reproducibility() -> None:
    pages = {
        1: [_listing("a", 16), _listing("b", 15), _listing("c", 6)],
        2: [_listing("c", 6), _listing("d", 5), _listing("e", 4)],
        3: [_listing("older", 1)],
    }

    def mock(request: httpx.Request) -> httpx.Response:
        assert request.url.params["format"] == "STANDARD" and request.url.params["game"] == "PTCG"
        return httpx.Response(200, json=pages[int(request.url.params["page"])])

    pilot = Pilot(date(2026, 1, 4), date(2026, 2, 1), weekly=2, maximum=3, seed=3)
    with httpx.Client(transport=httpx.MockTransport(mock)) as http:
        plan = ListingPlan(pilot)
        plan.advance(LimitlessPlay(RequestBudget(http, maximum=1, timeout=3)), pages=1)
        assert plan.next_page == 2 and not plan.complete
        plan.advance(LimitlessPlay(RequestBudget(http, maximum=2, timeout=3)), pages=2)
        assert plan.complete and plan.duplicate_count == 1
        assert len(plan.events) == 5
    selected = plan.select()
    assert len(selected) == 3 and len({event.week for event in selected}) == 3
    reversed_plan = ListingPlan(pilot, events=dict(reversed(list(plan.events.items()))))
    assert reversed_plan.select() == selected
    assert any(value["listing_candidates"] == 0 for value in plan.weekly_summary().values())


def test_changed_page_order_does_not_advance_the_cursor() -> None:
    api = Mock()
    api.listings.side_effect = [[_listing("a", 6)], [_listing("b", 7)]]
    plan = ListingPlan(Pilot(date(2026, 1, 1), date(2026, 2, 1)))
    with pytest.raises(SourceReadError, match="order changed"):
        plan.advance(api, pages=2)
    assert plan.next_page == 2 and list(plan.events) == ["a"]


@pytest.mark.parametrize("caps", [{"weekly": 11}, {"maximum": 301}, {"weekly": 0}])
def test_pilot_rejects_out_of_scope_caps(caps: dict) -> None:
    with pytest.raises(ValueError):
        Pilot(date(2026, 1, 1), date(2026, 2, 1), **caps)


def test_minimized_composition_excludes_identity_and_finality() -> None:
    api = Mock()
    api.details.return_value = {**_listing("test", 4), "isOnline": True, "organizer": "private"}
    api.standings.return_value = [
        {
            "name": "private",
            "player": "private",
            "country": "private",
            "placing": 1,
            "decklist": {
                "pokemon": [{"set": "TWM", "number": "014", "count": 60}],
                "trainer": [],
                "energy": [],
            },
        },
        {"decklist": None},
        {
            "decklist": {
                "pokemon": [{"set": "TWM", "number": "014", "count": 59}],
                "trainer": [],
                "energy": [],
            }
        },
    ]
    event = Event("test", datetime(2026, 1, 4, tzinfo=UTC))
    result = observe_event(api, event, "example")
    assert result["completion_status"] == "unknown"
    assert (
        result["eligible_decks"]
        == result["missing_decklists"]
        == result["ineligible_decklists"]
        == 1
    )
    assert result["decks"][0]["cards"][0]["collector_number"] == "014"
    assert "private" not in json.dumps(result) and "placing" not in json.dumps(result)
    api.details.return_value["isOnline"] = False
    assert observe_event(api, event, "example") == {"outcome": "in_person"}
    api.standings.assert_called_once()
