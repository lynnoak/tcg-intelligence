"""Fiction-2 integration without MongoDB, network access or prebuilt files."""

from collections import Counter
from copy import deepcopy
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from tcg_intelligence.metrics.adoption import _Counts
from tcg_intelligence.metrics.intelligence import weekly_features
from tcg_intelligence.ml.artifacts import digest, forecast_set_adoption, read, verify, write
from tcg_intelligence.ml.build import build
from tcg_intelligence.ml.evaluation import direction, evaluate, scores, select
from tcg_intelligence.ml.features import PEN, SHARE, WEEK, project
from tcg_intelligence.ml.forecasting import LAST, MEAN, RIDGE, constrain, fit, fold
from tcg_intelligence.pipeline.dashboard_demo import END, HASH2, RELEASES, RUN2, START, generate


@pytest.fixture(scope="module")
def demo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("fiction2")
    generate(path, v2=True)
    return path


def test_fiction2_deterministic(demo: Path, tmp_path: Path) -> None:
    generate(tmp_path, v2=True)
    for name in (
        "evidence/observations.json",
        "evidence/manifest.json",
        "events.json",
        "generator.json",
    ):
        assert digest(demo / name) == digest(tmp_path / name)
    assert digest(demo / "evidence/observations.json") == HASH2
    with pytest.raises(ValueError):
        generate(demo, v2=True)


def test_scope_and_slots(demo: Path) -> None:
    events = read(demo / "evidence/observations.json")["events"]
    manifest = read(demo / "evidence/manifest.json")
    assert len(manifest["requests"]) <= 200
    assert len(events) == 45
    weeks = Counter()
    slots = Counter()
    for e in events:
        day = date.fromisoformat(e["scheduled_start"][:10])
        assert START <= day < END and len(e["standings"]) <= 64
        weeks[(day - START).days // 7] += 1
        for deck in e["standings"]:
            if deck["deck_state"] != "eligible":
                continue
            counts = Counter()
            for card in deck["cards"]:
                assert RELEASES[card["set_code"]] <= day
                counts[card["set_code"]] += card["quantity"]
            assert sum(counts.values()) == 60
            slots.update(counts.values())
    assert max(weeks.values()) <= 5
    assert set(slots) == {4, 8, 12, 16, 20, 24}


@pytest.fixture(scope="module")
def weekly(demo: Path) -> list[dict]:
    counts = [_Counts() for _ in range(13)]
    for e in read(demo / "evidence/observations.json")["events"]:
        c = counts[(date.fromisoformat(e["scheduled_start"][:10]) - START).days // 7]
        c.events += 1
        for deck in e["standings"]:
            c.standings += 1
            c.available += deck["deck_state"] != "missing"
            if deck["deck_state"] == "eligible":
                c.deck(deck["cards"])
    periods = [
        {
            "start": str(START + i * WEEK),
            "end_exclusive": str(START + (i + 1) * WEEK),
            "sample": c.sample(),
            "counts": c,
            "evidence": [],
        }
        for i, c in enumerate(counts)
    ]
    return weekly_features(
        {
            "periods": periods,
            "filters": {"period": "week"},
            "batch_id": "test",
            "origin": "synthetic",
        },
        RELEASES,
    )


def test_targets_diverge(weekly: list) -> None:
    a, b = [weekly[i * 12 + 7]["observed"] for i in (7, 8)]
    assert b[PEN] > a[PEN] and b[SHARE] < a[SHARE]


def test_calendar_and_release(weekly: list) -> None:
    data = project(weekly)
    assert len(data) == 168
    assert data[11]["reason"] == "pre-release"
    assert data[24]["coverage"]["status"] == "insufficient"
    assert data[48]["x"][2] is None
    assert data[60]["x"][0] == weekly[48]["observed"][PEN]
    assert data[-1]["labels"][PEN] is None
    assert data[-1]["week"] == str(END)
    with pytest.raises(ValueError):
        project(weekly[:12] + weekly[24:])


def test_future_mutations_do_not_change_forecast(weekly: list) -> None:
    data = project(weekly)
    copy = deepcopy(data)
    for r in copy:
        if r["week"] >= "2026-03-23":
            r["labels"][PEN] = 1
    before, after = [evaluate(d)[PEN] for d in (data, copy)]
    assert before["development"] == after["development"]
    assert before["selected"] == after["selected"]
    for a, b in zip(
        before["final"]["predictions"][:12], after["final"]["predictions"][:12], strict=True
    ):
        assert a["predictions"] == b["predictions"]


def test_reject_leaky_features(weekly: list) -> None:
    rows = deepcopy(weekly)
    rows[-1]["features"][PEN]["lags"][0] = 99
    with pytest.raises(ValueError):
        project(rows)


def test_history_and_pipeline(weekly: list) -> None:
    data = project(weekly)
    training = [r for r in data if r["week"] < "2026-03-02" and not r["reason"]]
    model = fit(training, PEN)
    assert len(training) == 34
    assert np.allclose(model["scale"].mean_, np.mean([r["x"] for r in training], axis=0))
    assert fit(training[:29], PEN) is None
    result = fold(data, "2026-03-02", PEN)[0]
    assert result["train_weeks"] == 3
    assert result["predictions"][LAST] == weekly[84]["observed"][PEN]
    assert result["predictions"][MEAN] == pytest.approx(
        np.mean([weekly[i * 12]["observed"][PEN] for i in (5, 6, 7)])
    )


def test_usage_bounds() -> None:
    assert constrain([-0.1, 1.2], PEN, True) == [0, 1]
    assert constrain([0.1, 0.3], SHARE, False) == [0.1, 0.3]
    assert constrain([0.1, 0.3], SHARE, True) == pytest.approx([0.25, 0.75])
    assert constrain([0, 0], SHARE, True) == [None, None]


def test_common_rows_and_scores() -> None:
    row = {
        "week": "a",
        "set_code": "x",
        "actual": 0.4,
        "latest": 0.3,
        "predictions": {LAST: 0.3, MEAN: 0.5, RIDGE: 0.4},
        "train_rows": 31,
    }
    metrics = scores([row, {**row, "predictions": {LAST: 0.2, MEAN: 0.3, RIDGE: None}}])
    assert all(m["rows"] == 1 for m in metrics)
    assert metrics[0]["mae_pp"] == pytest.approx(10)
    assert metrics[1]["rmse_pp"] == pytest.approx(10)
    assert metrics[2]["direction"] == 1 and metrics[0]["direction"] == 0
    assert metrics[2]["top3"] is None
    assert direction(-0.005) == direction(0.005) == 0


def test_method_selection() -> None:
    dev = [
        {
            "week": w,
            "set_code": "x",
            "actual": 0.4,
            "latest": 0.3,
            "predictions": {LAST: 0.3, MEAN: 0.5, RIDGE: 0.4},
            "train_rows": 31,
        }
        for w in "abc"
    ]
    assert select(dev)[0] == RIDGE
    assert select(dev[:2])[0] is None
    for row in dev:
        row["predictions"][RIDGE] = 0.301
        row["predictions"][MEAN] = 0.6
    assert select(dev)[0] == LAST


@pytest.fixture
def artifacts(tmp_path: Path, weekly: list) -> Path:
    (tmp_path / "evidence").mkdir()
    write(tmp_path / "evidence/manifest.json", {"context": "synthetic"})
    write(tmp_path / "weekly.json", weekly)
    with patch("tcg_intelligence.ml.build.evidence", return_value=(None, Mock(batch_id="test"))):
        build(tmp_path)
        first = verify(tmp_path)
        build(tmp_path)
        assert first == verify(tmp_path)
    return tmp_path


def test_forecast_contract(artifacts: Path) -> None:
    row = forecast_set_adoption("F00", SHARE, path=artifacts)
    assert row["acquisition"] == RUN2 and row["target_week"] == str(END)
    assert row["train_rows"] == 94
    assert sum(
        r["prediction"] for r in read(artifacts / "forecasts.json") if r["target"] == SHARE
    ) == pytest.approx(1)
    write(artifacts / "features.json", [])
    with pytest.raises(ValueError):
        verify(artifacts)


def test_predictive_page(artifacts: Path) -> None:
    with (
        patch("tcg_intelligence.pipeline.dashboard_demo.directory", return_value=artifacts),
        patch("tcg_intelligence.pipeline.dashboard_demo.evidence", side_effect=ValueError),
        patch("tcg_intelligence.ml.forecasting.fit", side_effect=AssertionError),
    ):
        app = AppTest.from_file(str(Path(__file__).parents[1] / "dashboard.py"), default_timeout=20)
        app.run()
        app.sidebar.radio[0].set_value("Predictive Intelligence").run()
        assert not app.exception and "Synthetic" in app.info[0].value
        assert app.metric[1].label == "Next week"
        assert any(t.value == "Model Evaluation" for t in app.subheader)
        app.selectbox[0].set_value(SHARE).run()
        assert not app.exception


def test_stale_and_unknown_release_abstain(weekly: list) -> None:
    rows = deepcopy(weekly)
    rows[-1]["observed"]["status"] = "missing"
    rows[-2]["availability"] = "unknown"
    projected = project(rows)
    next_week = fold(projected, str(END), PEN)
    assert next_week[-1]["reason"] == "stale or insufficient previous week"
    assert next_week[-2]["reason"] == "unknown"
    for r in next_week[-2:]:
        assert set(r["predictions"].values()) == {None}
    assert not next_week[0]["complete_universe"]
    # A missing target outcome may suppress scoring but cannot suppress its forecast.
    observed = fold(projected, str(END - WEEK), PEN)[-1]
    assert observed["actual"] is None and observed["predictions"][LAST] is not None


def test_observed_zero_and_growth_ties() -> None:
    dev = [
        {
            "week": "w",
            "set_code": str(i),
            "actual": 0.4 if i < 3 else 0,
            "latest": 0,
            "predictions": {LAST: 0, MEAN: 0, RIDGE: 0},
            "train_rows": 31,
        }
        for i in reversed(range(6))
    ]
    m = scores(dev)[0]
    assert m["rows"] == 6 and m["top3"] == 1 and m["direction"] == 0.5
