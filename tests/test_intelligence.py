"""Offline dashboard and analytical contract checks."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from streamlit.testing.v1 import AppTest

from tcg_intelligence.metrics.adoption import AdoptionQuery, _Counts, adoption_snapshot
from tcg_intelligence.metrics.intelligence import (
    entities,
    explain_set_growth,
    quality,
    values,
    weekly_features,
)
from tcg_intelligence.pipeline.dashboard_demo import END, START, generate


def test_reproducible_demo(tmp_path: Path) -> None:
    for folder in ("first", "second"):
        generate(tmp_path / folder)
    a, b = [tmp_path / f / "evidence" for f in ("first", "second")]
    for name in ("manifest.json", "observations.json"):
        assert (a / name).read_bytes() == (b / name).read_bytes()
    manifest = json.loads((a / "manifest.json").read_bytes())
    events = json.loads((a / "observations.json").read_bytes())["events"]
    assert len(manifest["requests"]) <= 200
    assert len(events) == 45
    assert max(len(e["standings"]) for e in events) <= 64
    assert sum(s["deck_state"] == "eligible" for e in events for s in e["standings"]) == 1719
    assert (
        manifest["payload_sha256"]
        == "72dcc1409f64b96ec0b52fd87569e8986b30b257e47b46c32dc13ff1fe69ff3d"
    )


def _period(i: int, amounts: list[tuple[str, int]] | None) -> dict:
    counts = _Counts()
    if amounts is not None:
        counts.events = 2
        counts.available = counts.standings = 30
        for _ in range(30):
            counts.deck(
                [{"set_code": "F00", "collector_number": n, "quantity": v} for n, v in amounts]
                + [
                    {
                        "set_code": "F01",
                        "collector_number": "01",
                        "quantity": 60 - sum(v for n, v in amounts),
                    }
                ]
            )
    return {
        "start": str(START + timedelta(weeks=i)),
        "end_exclusive": str(START + timedelta(weeks=i + 1)),
        "counts": counts,
        "sample": counts.sample(),
        "evidence": [],
    }


def _snapshot(*rows) -> dict:
    return {
        "periods": [_period(i, r) for i, r in enumerate(rows)],
        "filters": {"period": "week"},
        "origin": "synthetic",
        "batch_id": "example",
    }


def _growth(a, b) -> dict:
    return explain_set_growth(_snapshot(a, b), "F00", str(START), str(START + timedelta(weeks=1)))


def test_duplicates_departures_ties_and_flat_share() -> None:
    result = _growth([("02", 2), ("02", 4)], [("01", 6)])
    assert result["contributors"] == [
        {"collector_number": "01", "contribution_pp": 10},
        {"collector_number": "02", "contribution_pp": -10},
    ]
    assert result["other_pp"] == result["change_pp"] == 0


def test_reference_and_residual() -> None:
    a = {"1": 9, "2": 3, "3": 1, "4": 2}
    b = {"1": 1, "5": 4, "6": 3, "7": 5}
    result = _growth(list(a.items()), list(b.items()))
    expected = {n: 100 * (b.get(n, 0) / 60 - a.get(n, 0) / 60) for n in a.keys() | b.keys()}
    top = result["contributors"]
    assert [r["collector_number"] for r in top] == ["1", "7", "5", "2", "6"]
    for row in top:
        assert row["contribution_pp"] == pytest.approx(expected[row["collector_number"]])
    assert result["other_pp"] == pytest.approx(-5)
    assert sum(r["contribution_pp"] for r in top) + result["other_pp"] == pytest.approx(
        sum(expected.values())
    )
    assert result["change_pp"] == pytest.approx(-100 / 30)


@pytest.mark.parametrize("a,b", [(None, []), ([], None), (None, None)])
def test_missing_denominator(a, b) -> None:
    assert _growth(a, b)["change_pp"] is None


def test_zero_and_unknown() -> None:
    snap = _snapshot([], None, [("2", 3)])
    rows = weekly_features(snap, {"F00": START, "F02": None, "F03": END})
    keys = [(r["start"], r["set_code"]) for r in rows]
    assert keys == sorted(set(keys)) and len(keys) == 9
    assert rows[0]["observed"]["C2-001"] == 0
    assert rows[0]["observed"]["ADOPT-02"] is None
    assert rows[1]["availability"] == "unknown"
    assert rows[2]["observed"]["C2-002"] is None
    assert rows[3]["observed"]["status"] == "missing"
    assert rows[6]["features"]["C2-001"]["lags"] == [None, 0, None]


def test_no_lookahead_and_late_data() -> None:
    snap = _snapshot([], [("a", 6)], [("a", 12)], [], [])

    def build() -> dict:
        return weekly_features(snap, {"F00": START})[3]["features"]["C2-001"]

    assert build()["mean3"] == pytest.approx(0.1)
    assert build()["lags"] == [0.2, 0.1, 0]
    snap["periods"][3] = _period(3, [("x", 20)])
    assert build()["lags"] == [0.2, 0.1, 0]
    snap["origin"] = "real"
    snap["periods"][2]["available_at"] = datetime(2026, 1, 26, tzinfo=UTC)
    assert build()["lags"] == [None] * 3


def test_filters_and_cohort() -> None:
    with patch("tcg_intelligence.metrics.adoption.select_observations", return_value=[]) as select:
        db = MagicMock()
        empty = adoption_snapshot(
            db, AdoptionQuery("C2-001", START, END), acquisition_id="demo", portfolio_coverage={}
        )
        select.assert_called_once_with(db, as_of=None, acquisition_id="demo", portfolio=True)
        assert not entities(empty)
    snap = _snapshot([("001", 6)])
    p = snap["periods"][0]
    assert entities(snap, True, "F00", "001") == [("F00", "001")]
    assert values(p, ("F00", None))["C2-001"] == 0.1
    assert quality(p)["known_set_copies"] == 1800
    p["portfolio_coverage"] = {"available_top64_decklists": 40}
    p["sample"]["standings"] = 50
    assert quality(p)["status"] == "insufficient"


def test_dashboard_pages() -> None:
    snap = _snapshot([("001", 6)], [("001", 4)])
    with (
        patch("tcg_intelligence.pipeline.dashboard_demo.evidence", return_value=(None, None)),
        patch("tcg_intelligence.storage.business_target.open_business_database"),
        patch("tcg_intelligence.pipeline.dashboard_demo.load_snapshot", return_value=snap) as read,
    ):
        app = AppTest.from_file(
            str(Path(__file__).parents[1] / "dashboard.py"), default_timeout=15
        ).run()
        assert not app.exception
        assert "Synthetic" in app.info[0].value
        assert read.call_args.args[2:] == ("week", START, END)
        app.sidebar.radio[0].set_value("Card Intelligence").run()
        assert not app.exception and app.title[0].value == "Card Intelligence"
        app.sidebar.text_input[0].set_value("absent").run()
        assert app.warning and not app.exception


def test_monthly_different_denominators_and_unidentified_printing() -> None:
    snap = _snapshot([("a", 6)], [("b", 12)])
    snap["filters"]["period"] = "month"
    a, b = snap["periods"]
    a.update(start="2026-01-01", end_exclusive="2026-02-01")
    b.update(start="2026-02-01", end_exclusive="2026-03-01")
    counts = b["counts"]
    for _ in range(30):
        counts.deck(
            [
                {"set_code": "F00", "collector_number": None, "quantity": 6},
                {"set_code": "F01", "collector_number": "01", "quantity": 54},
            ]
        )
    counts.available = counts.standings = 60
    b["sample"] = counts.sample()
    result = explain_set_growth(snap, "F00", a["start"], b["start"])
    assert [r["share"]["denominator"] for r in result["comparison"]] == [1800, 3600]
    assert [r["contribution_pp"] for r in result["contributors"]] == [-10, 10]
    assert result["other_pp"] == result["change_pp"] == 5


def test_observed_event_without_attributed_copies() -> None:
    snap = _snapshot(None, [])
    first, second = snap["periods"]
    counts = first["counts"]
    counts.events = 1
    counts.deck([{"set_code": None, "quantity": 60}])
    first["sample"] = counts.sample()
    assert quality(first)["status"] == "insufficient"
    assert explain_set_growth(snap, "F00", first["start"], second["start"])["status"] == "undefined"


def test_partial_weeks_and_reversed_comparisons_rejected() -> None:
    snap = _snapshot([], [])
    first, second = snap["periods"]
    with pytest.raises(ValueError):
        explain_set_growth(snap, "F00", second["start"], first["start"])
    first["end_exclusive"] = "2026-01-08"
    with pytest.raises(ValueError):
        weekly_features(snap, {"F00": START})


def test_private_switch_and_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    import streamlit as st

    from tcg_intelligence.pipeline import private_analytics as private
    from tcg_intelligence.pipeline.research import START as real_start

    monkeypatch.setenv("TCG_DATA_USE_POLICY", "real_local_research")
    original = st.get_option
    monkeypatch.setattr(
        st, "get_option", lambda k: "127.0.0.1" if k == "server.address" else original(k)
    )
    batch = MagicMock(batch_id="private")
    batch.batch.portfolio_coverage = {}
    snap = _snapshot([("01", 4)], [("01", 5)])
    st.cache_data.clear()
    st.cache_resource.clear()
    with (
        patch.object(
            private, "source_info", return_value={"acquisition_id": "local", "batch_id": "private"}
        ),
        patch.object(private, "metadata", return_value=({}, {}, {})),
        patch.object(private, "load_private", return_value=snap) as live,
        patch(
            "tcg_intelligence.storage.portfolio_evidence.read_portfolio",
            return_value=(MagicMock(context="real"), batch),
        ),
        patch("tcg_intelligence.pipeline.dashboard_demo.evidence", return_value=(None, None)),
        patch("tcg_intelligence.storage.business_target.open_business_database"),
        patch("tcg_intelligence.pipeline.dashboard_demo.load_snapshot", return_value=snap) as demo,
    ):
        app = AppTest.from_file(
            str(Path(__file__).parents[1] / "dashboard.py"), default_timeout=15
        ).run()
        assert not app.exception and live.call_args.args[-2] == real_start
        assert not demo.called
        mode = app.sidebar.radio[1]
        app.sidebar.radio[1].set_value(mode.options[1]).run()
        assert not app.exception and demo.call_args.args[-2] == START
        app.sidebar.radio[1].set_value(mode.options[0]).run()
        assert not app.exception and "Private research" in app.info[0].value
        assert live.call_count == demo.call_count == 2
    st.cache_data.clear()
    st.cache_resource.clear()


def test_retrospective_abstention(tmp_path: Path) -> None:
    from tcg_intelligence.ml.artifacts import read
    from tcg_intelligence.pipeline.private_models import experiment
    from tcg_intelligence.pipeline.research import START as real_start

    snap = _snapshot(*([[("001", 6)]] * 13))
    snap.update(origin="real", batch_id="offline")
    for i, period in enumerate(snap["periods"]):
        day = real_start + timedelta(weeks=i)
        period.update(
            start=str(day),
            end_exclusive=str(day + timedelta(weeks=1)),
            available_at=datetime(2026, 12, 14, tzinfo=UTC),
        )
    dates = {"F00": real_start, "F01": None}
    strict = weekly_features(snap, dates)
    replay = weekly_features(snap, dates, calendar_replay=True)
    experiment(tmp_path, snap, strict, replay)
    assert read(tmp_path / "monitoring.json")["strict_features"] == 0
    forecasts = read(tmp_path / "forecasts.json")
    assert len(forecasts) == 4
    example = next(r for r in forecasts if r["set_code"] == "F00")
    assert example["references"]["Last Value"] is not None
    assert example["reference_status"] == "Retrospective only" and example["selection_reason"]
    assert all(r["prediction"] is None and r["method"] is None for r in forecasts)


def test_activity_does_not_backfill_or_impute() -> None:
    from tcg_intelligence.ml.features import project

    snap = _snapshot([], None, [("001", 6)], [], [("001", 3)])
    snap["origin"] = "real"
    for period in snap["periods"]:
        period["available_at"] = datetime(2026, 12, 14, tzinfo=UTC)
    weekly = weekly_features(snap, {"F00": None}, calendar_replay=True, activity=True)
    assert [r["availability"] for r in weekly] == [
        "unknown",
        "unknown",
        "observed_active",
        "unknown",
        "observed_active",
    ]
    assert weekly[0]["observed"]["C2-001"] == 0
    assert weekly[1]["observed"]["C2-001"] is None
    data = project(weekly, calendar_replay=True)
    assert data[0]["labels"]["C2-001"] is None
    assert data[2]["x"][0] is None and data[4]["x"][0] is None
    assert data[3]["x"][3] == 0.1
    assert weekly[2]["release_date"] is None


def test_catalog_does_not_change_denominators() -> None:
    snap = _snapshot([("001", 6)], [("001", 3)])
    snap["origin"] = "real"
    a = weekly_features(snap, {"F00": None}, calendar_replay=True)
    b = weekly_features(snap, {"F00": START}, calendar_replay=True, activity=True)
    assert [r["observed"] for r in a] == [r["observed"] for r in b]
    assert b[0]["availability"] == "verified_released"
    with pytest.raises(ValueError):
        weekly_features(dict(snap, origin="synthetic"), {"F00": None}, activity=True)
