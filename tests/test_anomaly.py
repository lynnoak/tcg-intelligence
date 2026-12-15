"""Offline monitoring checks with derived fixtures and no database or model downloads."""

import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from sklearn.ensemble import IsolationForest
from streamlit.testing.v1 import AppTest

from tcg_intelligence.metrics.adoption import _Counts
from tcg_intelligence.metrics.intelligence import weekly_features
from tcg_intelligence.ml import anomaly as a
from tcg_intelligence.ml.anomaly_artifacts import detect_set_anomalies, load_monitor, location
from tcg_intelligence.ml.anomaly_build import build
from tcg_intelligence.ml.anomaly_evaluation import evaluate
from tcg_intelligence.ml.artifacts import digest, write
from tcg_intelligence.ml.features import PEN, SHARE, WEEK
from tcg_intelligence.pipeline.dashboard_demo import RELEASES, RUN2, START


def _row(i: int, code: str = "F00") -> dict:
    return {
        "start": str(START + i * WEEK),
        "set_code": code,
        "evidence": [],
        "availability": "released",
        "observed": {
            "events": 2,
            "eligible_decks": 30,
            "decklist_coverage": 0.8,
            "structural_coverage": 0.8,
            "status": "sufficient",
            PEN: 0.2 + i * 0.01,
            SHARE: 0.04 + i * 0.002,
            "ADOPT-02": 0.5 + i * 0.005,
        },
    }


def test_historical_only() -> None:
    rows = [_row(i) for i in range(11)]
    rows[9]["observed"][PEN] = 0.99
    ref = a.anomaly_features(rows)[9]["metrics"][PEN]
    assert ref["n"] == 8 and ref["median"] == pytest.approx(0.245)
    assert ref["previous"] == pytest.approx(0.28)
    assert ref["change_pp"] == pytest.approx(71)
    rows[10]["observed"][PEN] = 0
    assert a.anomaly_features(rows)[9]["metrics"][PEN] == ref


def test_missing_calendar_week() -> None:
    rows = [_row(i) for i in (0, 1, 3)]
    assert a.anomaly_features(rows)[-1]["changes"] == [None] * 3
    rows[1]["observed"]["status"] = "missing"
    assert a.anomaly_features(rows)[1]["gate"] == a.MISSING


@pytest.mark.parametrize(
    "key,value",
    [
        ("decklist_coverage", 0.799),
        ("structural_coverage", 0.79),
        ("events", 1),
        ("eligible_decks", 29),
    ],
)
def test_current_coverage(key: str, value: float) -> None:
    rows = [_row(i) for i in range(9)]
    rows[7]["observed"][key] = value
    rows[7]["observed"][PEN] = 0.98
    results = a.detect(a.anomaly_features(rows))
    assert all(v["status"] == a.COVERAGE for v in results[7]["methods"].values())
    assert results[8]["changes"] == [None] * 3


def test_release_status_and_undefined() -> None:
    rows = [_row(i) for i in range(3)]
    rows[0]["availability"] = "pre-release"
    rows[1]["availability"] = "unknown"
    rows[2]["observed"]["ADOPT-02"] = None
    results = a.detect(a.anomaly_features(rows))
    assert [r["gate"] for r in results] == [a.UNAVAILABLE, a.UNKNOWN, None]
    assert results[2]["methods"][a.FOREST]["status"] == a.UNDEFINED
    assert results[2]["methods"][a.MAD]["status"] == a.HISTORY


def test_zero_mad_and_signed_directions() -> None:
    flat = a.reference([0.2] * 6, 0.8, 0.2, PEN)
    assert flat["z"] is None and flat["status"] == "zero MAD"
    for current, sign in ((0, "down"), (0.9, "up")):
        result = a.reference([0.4, 0.405, 0.41, 0.42, 0.43], current, 0.4, PEN)
        assert result["status"] == a.ALERT and result["direction"] == sign
        assert result["current"] == current
    assert a.reference([0.2] * 4, 1, 0.2, PEN)["status"] == a.HISTORY
    assert a.reference([0.1, 0.1001, 0.1002, 0.1003, 0.1004], 0.11, 0.1, PEN)["status"] == a.NORMAL


def test_forest_history_threshold_and_orientation() -> None:
    rows = [_row(i, f"F{j:02}") for i in range(7) for j in range(10)]
    for i, r in enumerate(rows):
        r["observed"][SHARE] += (i % 7) * 0.001
    features = a.anomaly_features(rows)
    train, current = features[:-10], features[-10:]
    assert a.forest_week(train[:-1], current)[0]["status"] == a.HISTORY
    with pytest.raises(ValueError):
        a.forest_week(train + current, current)
    x = [r["changes"] for r in train if None not in r["changes"]]
    model = IsolationForest(**a.CONFIG).fit(x)
    results = a.forest_week(train, current)
    assert results == a.forest_week(train, current)
    assert results[0]["train_weeks"] == 5 and results[0]["train_rows"] == 50
    assert results[0]["threshold"] == pytest.approx(np.quantile(-model.score_samples(x), 0.95))
    assert results[0]["score"] == pytest.approx(-model.score_samples([current[0]["changes"]])[0])
    changed = deepcopy(current)
    changed[-1]["changes"] = [40.0, 30.0, 20.0]
    assert a.forest_week(train, changed)[0] == results[0]
    assert all(r["status"] == a.NORMAL for r in results)


def test_events_are_evaluation_only() -> None:
    rows = [_row(i) for i in range(9)]
    rows[7]["observed"][PEN] = 0.99
    results = a.detect(a.anomaly_features(rows))
    copy = deepcopy(results)
    labels = {"week_index_base": 0, "F00 increase": 7, "F00 early": 1, "F00 missed": 6}
    report = evaluate(results, labels)["primary"][a.MAD]
    assert report["hits"] == 1 and report["assessable"] == 2 and report["recall"] == 0.5
    assert report["precision"] is report["f1"] is None
    unlabeled = evaluate(results, {"week_index_base": 0})["primary"][a.MAD]
    assert unlabeled["unannotated_alerts"] == report["alerts"]
    assert results == copy


@pytest.fixture(scope="module")
def published(tmp_path_factory: pytest.TempPathFactory) -> Path:
    source = tmp_path_factory.mktemp("monitor") / "source"
    (source / "evidence").mkdir(parents=True)
    for name in ("manifest", "observations"):
        write(source / "evidence" / f"{name}.json", {})
    periods = []
    for i in range(13):
        c = _Counts(events=4, standings=40, available=40)
        size = 42 if i == 8 else 10 + i % 6
        for _ in range(40):
            c.deck(
                [
                    {"set_code": "F07", "collector_number": "007", "quantity": size},
                    {"set_code": "F00", "collector_number": "001", "quantity": 60 - size},
                ]
            )
        periods.append(
            {
                "start": str(START + i * WEEK),
                "end_exclusive": str(START + (i + 1) * WEEK),
                "counts": c,
                "sample": c.sample(),
                "evidence": [],
            }
        )
    snapshot = {
        "origin": "synthetic",
        "batch_id": "mock",
        "filters": {"period": "week"},
        "periods": periods,
    }
    write(source / "weekly.json", weekly_features(snapshot, RELEASES))
    write(source / "events.json", {"week_index_base": 0, "F07 test": 8})
    write(source / "model_manifest.json", {"batch_id": "mock"})
    with patch("tcg_intelligence.ml.anomaly_build.verify", return_value={"batch_id": "mock"}):
        build(source, snapshot)
        manifest = location(source) / "anomaly_manifest.json"
        before = digest(manifest)
        build(source, snapshot)
        assert before == digest(manifest)
    return source


def test_growth_and_provenance(published: Path) -> None:
    with patch("tcg_intelligence.ml.anomaly_artifacts.verify", return_value={"batch_id": "mock"}):
        result = detect_set_anomalies(
            source=published, set_code="F07", week="2026-03-02", method=a.MAD, status=a.ALERT
        )
        assert len(result) == 1 and result[0]["acquisition"] == RUN2
        json.dumps(result, allow_nan=False)
        growth = result[0]["growth"]
        assert growth["change_pp"] == pytest.approx(
            sum(c["contribution_pp"] for c in growth["contributors"]) + growth["other_pp"]
        )
        assert [p["denominator"] for p in growth["periods"]] == [2400, 2400]
        with pytest.raises(ValueError):
            detect_set_anomalies(source=published, acquisition_id="other")
        with (
            patch("tcg_intelligence.ml.anomaly_artifacts.digest", return_value="wrong"),
            pytest.raises(ValueError),
        ):
            load_monitor(published)


def test_anomaly_rendering(published: Path) -> None:
    with (
        patch("tcg_intelligence.ml.anomaly_artifacts.verify", return_value={"batch_id": "mock"}),
        patch("tcg_intelligence.ml.anomaly.IsolationForest.fit", side_effect=AssertionError),
    ):
        app = AppTest.from_string(
            "import runpy\nfrom pathlib import Path\nrunpy.run_path("
            + repr(str(Path(__file__).parents[1] / "dashboard.py"))
            + ")['_monitor'](Path("
            + repr(str(published))
            + "))",
            default_timeout=15,
        ).run()
        assert not app.exception
        assert "Synthetic" in app.caption[0].value
        assert any(t.value == "Anomaly evaluation" for t in app.subheader)
        app.radio[0].set_value(a.FOREST).run()
        assert not app.exception
        app.selectbox[0].set_value("2026-01-05").run()
        assert not app.exception
