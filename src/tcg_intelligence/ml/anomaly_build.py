"""Explicit offline build from frozen fiction-2 evidence and published observations."""

from datetime import date
from importlib.metadata import version
from pathlib import Path

from tcg_intelligence.config import Settings
from tcg_intelligence.metrics.intelligence import explain_set_growth
from tcg_intelligence.pipeline.dashboard_demo import (
    END,
    RUN2,
    START,
    directory,
    evidence,
    load_snapshot,
)
from tcg_intelligence.storage.business_target import open_business_database

from . import anomaly as a
from .anomaly_artifacts import FILES, SOURCES, VERSION, location
from .anomaly_evaluation import evaluate, stress_test
from .artifacts import digest, read, verify, write
from .features import SHARE, WEEK


def attach_growth(rows: list[dict], snapshot: dict) -> None:
    for row in rows:
        if not any(r["status"] == a.ALERT for r in row["methods"].values()) or row["metrics"][
            SHARE
        ]["change_pp"] in (None, 0):
            continue
        week = row["week"]
        previous = str(date.fromisoformat(week) - WEEK)
        explanation = explain_set_growth(snapshot, row["set_code"], previous, week)
        if (
            explanation["change_pp"] is None
            or abs(explanation["change_pp"] - row["metrics"][SHARE]["change_pp"]) > 1e-9
        ):
            raise ValueError("Published share change disagrees with weekly evidence.")
        row["growth"] = {k: explanation[k] for k in ("contributors", "change_pp", "other_pp")}
        row["growth"]["periods"] = [
            {
                "week": p["start"],
                "denominator": p["share"]["denominator"],
                "evidence": p["evidence"],
            }
            for p in explanation["comparison"]
        ]


def build(source: Path, snapshot: dict) -> dict:
    model = verify(source)
    weekly = read(source / "weekly.json")
    if (
        model["batch_id"] != snapshot["batch_id"]
        or snapshot["origin"] != "synthetic"
        or len(weekly) != 156
    ):
        raise ValueError("Expected the frozen synthetic portfolio.")
    features = a.anomaly_features(weekly)
    results = a.detect(features)
    attach_growth(results, snapshot)
    report = evaluate(results, read(source / "events.json"))
    report["stress"] = stress_test(weekly)
    base = location(source)
    if base.resolve() != base.absolute():
        raise ValueError("Redirected anomaly output directory.")
    base.mkdir(exist_ok=True)
    for name, value in zip(FILES, (features, results, report), strict=True):
        write(base / name, value)
    manifest = {
        "version": VERSION,
        "dataset": "fiction-2",
        "acquisition": RUN2,
        "batch_id": model["batch_id"],
        "metrics": a.METRICS,
        "methods": a.METHODS,
        "weeks": sorted({r["week"] for r in features}),
        "coverage": a.QUALITY,
        "floors_pp": a.FLOORS,
        "window_weeks": a.WINDOW,
        "minimum_history": a.MIN_HISTORY,
        "mad_threshold": a.Z_THRESHOLD,
        "zero_mad": "abstain per metric",
        "forest": a.CONFIG,
        "evaluation_policy": "Exact set and UTC week, positive annotations only",
        "stress_policy": "Last week versus previous, independent joint shifts of +/-20, 4 and 20 pp, clipped to [0,1]",
        "forest_features": "Adjacent signed changes in pp in metrics order",
        "min_rows": a.MIN_ROWS,
        "min_weeks": a.MIN_WEEKS,
        "threshold_quantile": a.QUANTILE,
        "orientation": "negative score_samples, higher is more unusual",
        "dependencies": {k: version(k) for k in ("numpy", "scikit-learn", "pymongo")},
        "sources": {n: digest(source / n) for n in SOURCES},
        "hashes": {n: digest(base / n) for n in FILES},
    }
    write(base / "anomaly_manifest.json", manifest)
    return report


def main() -> None:
    source = directory(v2=True)
    _, batch = evidence(source, v2=True)
    with open_business_database(Settings()) as db:
        snapshot = load_snapshot(db, batch, "week", START, END, v2=True)
    report = build(source, snapshot)
    for name, metrics in report["primary"].items():
        print(name, {k: v for k, v in metrics.items() if k != "weekly"})


if __name__ == "__main__":
    main()
