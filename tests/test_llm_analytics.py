"""Offline production adapters over canonical counts and frozen synthetic evidence."""

import json
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from tcg_intelligence.llm import analytics as a
from tcg_intelligence.llm.supervised import guard
from tcg_intelligence.metrics.adoption import AdoptionQuery, _Counts, query_adoption
from tcg_intelligence.metrics.intelligence import explain_set_growth

ROOT = Path(__file__).parents[1] / "configs/llm"


def test_monthly_and_missing_observation() -> None:
    q = a.SetRequest(
        set_code="F07",
        start="2026-02-01",
        end="2026-04-01",
        metric="usage_share",
        mode="time_series",
        period="month",
    )
    assert a.following(a.date.fromisoformat(q.start), q.period) == a.date(2026, 3, 1)
    snap = sample()
    empty = _Counts()
    snap["periods"] = [
        {"start": q.start, "end_exclusive": "2026-03-01", "counts": empty, "sample": empty.sample()}
    ]
    r = a.project(snap, q)
    assert r["status"] == "unavailable" and r["rows"][0]["value"] is None


@pytest.mark.parametrize("bad", [{"set_code": "F07"}, {"top": 0}, {"top": 21}])
def test_set_rank_restrictions(bad: dict) -> None:
    with pytest.raises(ValueError):
        a.SetRequest(mode="ranking", metric="usage_share", **WINDOW, **bad)


def test_private_loader_requires_explicit_authorization() -> None:
    from tcg_intelligence.config import Settings
    from tcg_intelligence.pipeline.private_analytics import load_private

    with pytest.raises(ValueError, match="Outside authorized"):
        load_private(
            Settings(data_use_policy="synthetic"),
            {"origin": "real"},
            {},
            "week",
            a.demo.START,
            a.demo.END,
        )


WINDOW = {"start": "2026-03-02", "end": "2026-03-09"}


def sample() -> dict:
    periods = []
    for start, end, copies in [("2026-02-23", "2026-03-02", 1), ("2026-03-02", "2026-03-09", 3)]:
        counts = _Counts()
        counts.events = counts.available = counts.standings = 1
        counts.deck(
            [
                {"set_code": "F07", "collector_number": "007", "quantity": copies},
                {"set_code": "F07", "collector_number": "001", "quantity": 2},
                {"set_code": "F01", "collector_number": "002", "quantity": 60 - copies - 2},
            ]
        )
        periods.append(
            {
                "start": start,
                "end_exclusive": end,
                "counts": counts,
                "sample": counts.sample(),
                "evidence": [],
                "available_at": None,
            }
        )
    return {
        "periods": periods,
        "filters": {"period": "week", "acquisition_id": a.demo.RUN2},
        "origin": "synthetic",
        "batch_id": "b",
    }


@pytest.fixture
def registry() -> Iterator:
    with patch.object(a.demo, "load_snapshot", side_effect=lambda *args, **kwargs: sample()):
        yield a.definitions(a.Analytics(None, SimpleNamespace(batch_id="b")))


@pytest.mark.parametrize("metric", list(a.KPI))
def test_exact_kpi_agreement(metric: str, registry: dict) -> None:
    card = a.KPI[metric].startswith("C1")
    tool = registry["query_card_adoption" if card else "query_set_adoption"]
    args = tool.inputs(
        metric=metric,
        start="2026-02-23",
        end=WINDOW["end"],
        mode="time_series",
        period="week",
        set_code="F07",
        **({"collector_number": "007"} if card else {}),
    )
    out = tool.run(args)
    query = AdoptionQuery(
        a.KPI[metric],
        a.date.fromisoformat(args.start),
        a.date.fromisoformat(args.end),
        period="week",
        set_code="F07",
        collector_number="007" if card else None,
    )
    with patch("tcg_intelligence.metrics.adoption.adoption_snapshot", return_value=sample()):
        expected = query_adoption(None, query)
    assert out.metric_id == query.metric
    assert [r.value for r in out.rows] == [p["results"][0]["value"] for p in expected["periods"]]


def test_growth_reconciles(registry: dict) -> None:
    q = a.GrowthRequest(set_code="F07", previous="2026-02-23", current=WINDOW["start"])
    actual = registry["explain_set_growth"].run(q)
    expected = explain_set_growth(sample(), "F07", q.previous, q.current)
    assert actual.growth.change_pp == expected["change_pp"]
    assert sum(
        x.contribution_pp for x in actual.growth.contributors
    ) + actual.growth.other_pp == pytest.approx(expected["change_pp"])


def test_ranking() -> None:
    q = a.CardRequest(metric="total_copies", set_code="F07", mode="ranking", top=2, **WINDOW)
    snapshot = sample()
    snapshot["periods"] = snapshot["periods"][1:]
    assert [r["collector_number"] for r in a.project(snapshot, q)["rows"]] == ["007", "001"]
    with pytest.raises(ValueError):
        guard("Rank the top 3 cards", {"mode": "single_entity"})
    with pytest.raises(ValueError):
        guard("Give usage share", {"mode": "single_entity", "metric": "penetration_rate"})


@pytest.mark.parametrize(
    "bad",
    [
        {"mode": "ranking"},
        {"collector_number": 7},
        {"period": "week"},
        {"start": "2026-03-09"},
        {"top": 21},
        {"database": "x"},
        {"metric": "C1-001"},
        {"mode": "time_series", "period": "month"},
        {"mode": "time_series", "period": "week", "start": "2026-03-03"},
    ],
)
def test_bad_input(bad: dict) -> None:
    with pytest.raises(ValueError):
        a.CardRequest.model_validate(
            {
                **WINDOW,
                "collector_number": "007",
                "metric": "total_copies",
                "set_code": "ÉON",
                **bad,
            }
        )


def test_scope_and_private_projection(registry: dict) -> None:
    q = a.CardRequest(set_code="ÉON", collector_number="007", metric="total_copies", **WINDOW)
    assert q.set_code == "ÉON" and q.collector_number == "007"
    with pytest.raises(RuntimeError):
        registry["query_card_adoption"].run(q)
    snapshot = sample()
    snapshot.update(origin="real", policy="real_public")
    with pytest.raises(ValueError):
        a.project(snapshot, q)
    snapshot["policy"] = "real_local_research"
    assert a.project(snapshot, q)["dataset"] == "portfolio-v1"


@pytest.mark.parametrize("status", ["available", "insufficient evidence", "unavailable"])
def test_forecast(registry: dict, status: str) -> None:
    target = "2026-04-13" if status == "unavailable" else "2026-04-06"
    raw = {
        "dataset": "fiction-2",
        "batch_id": "b",
        "acquisition": a.demo.RUN2,
        "evaluation_sha256": "a",
        "coverage": {
            "events": 1,
            "eligible_decks": 1,
            "decklist_coverage": 1.0,
            "structural_coverage": 1.0,
            "status": "sufficient",
        },
        "forecast_origin": "2026-04-06T00:00:00Z",
        "origin_week": "2026-03-30",
        "target_week": "2026-04-06",
        "method": "Last Value",
        "reason": None,
        "uncertainty": "unquantified",
        "status": "insufficient evidence" if status == "insufficient evidence" else "available",
        "prediction": 0.2,
    }
    with (
        patch.object(a, "forecast_set_adoption", return_value=raw),
        patch.object(
            a, "read", return_value={"C2-001": {"selected": "Last Value", "final": {"metrics": []}}}
        ),
    ):
        r = registry["get_set_forecast"].run(
            a.ForecastRequest(set_code="F07", metric="usage_share", target_week=target)
        )
    assert r.status == status and r.rows[0].value == (0.2 if status == "available" else None)


@pytest.mark.parametrize(
    ("status", "assessment"),
    [
        ("normal", "normal"),
        ("adoption anomaly", "flagged"),
        ("missing observation", "unassessable"),
    ],
)
def test_assessment(status: str, assessment: str, registry: dict) -> None:
    raw = {
        "dataset": "fiction-2",
        "batch_id": "b",
        "acquisition": a.demo.RUN2,
        "evaluation_sha256": "a",
        "coverage": {
            "events": 0,
            "eligible_decks": 0,
            "decklist_coverage": None,
            "structural_coverage": None,
            "status": "missing",
        },
        "metrics": {
            "C2-002": {"current": None, "median": None, "reference_weeks": [], "status": status}
        },
        "status": status,
    }
    with patch.object(a, "detect_set_anomalies", return_value=[raw]):
        r = registry["get_set_anomalies"].run(
            a.AnomalyRequest(set_code="F07", metric="penetration_rate", week="2026-03-02")
        )
    assert r.anomaly.assessment == assessment and r.rows[0].value is None


def test_freeze(registry: dict) -> None:
    assert a.schemas() == json.loads((ROOT / "analytics_schemas.json").read_text("utf8"))
    cases = json.loads((ROOT / "analytics_cases.json").read_text("utf8"))["cases"]
    expected = json.loads((ROOT / "analytics_expected.json").read_text("utf8"))
    assert len({c["id"] for c in cases}) == len(cases) == 15
    for case in cases:
        if case["tool"]:
            t = registry[case["tool"]]
            assert (
                t.inputs.model_validate(case["args"]).model_dump()
                == expected[case["id"].split("-")[0]]["filters"]
            )
