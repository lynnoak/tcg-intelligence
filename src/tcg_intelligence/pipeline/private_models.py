"""Separate retrospective research diagnostics from strict publication-time forecasts."""

from collections import Counter
from pathlib import Path

from tcg_intelligence.ml import anomaly as a
from tcg_intelligence.ml.anomaly_build import attach_growth
from tcg_intelligence.ml.artifacts import write
from tcg_intelligence.ml.evaluation import evaluate
from tcg_intelligence.ml.features import FIELDS, TARGETS, WEEK, project, vector
from tcg_intelligence.ml.forecasting import fold

from .research import END


def frequency(rows: list[dict], method: str) -> dict:
    counts = Counter(r["methods"][method]["status"] for r in rows)
    eligible = sum(counts[k] for k in a.ELIGIBLE)
    return {
        "statuses": dict(counts),
        "eligible": eligible,
        "alerts": counts[a.ALERT],
        "frequency": counts[a.ALERT] / eligible if eligible else None,
    }


def monitor(weekly: list[dict], snapshot: dict) -> tuple[list, dict]:
    rows = a.detect(a.anomaly_features(weekly))
    attach_growth(rows, snapshot)
    paired = [r for r in rows if all(r["methods"][m]["status"] in a.ELIGIBLE for m in a.METHODS)]
    by_week = {
        w: {m: frequency([r for r in rows if r["week"] == w], m) for m in a.METHODS}
        for w in sorted({r["week"] for r in rows})
    }
    report = {
        "origin": "real",
        "batch_id": snapshot["batch_id"],
        "methods": a.METHODS,
        "metrics": a.METRICS,
        "weeks": list(by_week),
        "weekly": by_week,
        "primary": {m: frequency(rows, m) for m in a.METHODS},
        "paired": {m: frequency(paired, m) for m in a.METHODS},
        "agreement": sum(
            all(r["methods"][m]["status"] == a.ALERT for m in a.METHODS) for r in paired
        ),
    }
    return rows, report


def experiment(base: Path, snapshot: dict, strict: list[dict], calendar: list[dict]) -> None:
    if snapshot.get("origin") != "real" or any(
        r["timing"] != "observed" or r["cohort"]["batch_id"] != snapshot["batch_id"] for r in strict
    ):
        raise ValueError("Private observations required.")
    if not strict or any(r["cohort"]["batch_id"] != snapshot["batch_id"] for r in calendar):
        raise ValueError("Forecast cohort mismatch.")
    data = project(calendar, calendar_replay=True)
    for r in data:
        r["complete_universe"] = False
    write(base / "features.json", data)
    report = evaluate(data)
    forecasts = []
    previous = {r["set_code"]: r for r in strict if r["end_exclusive"] == str(END)}
    for t in TARGETS:
        chosen = report[t]["selected"]
        for r in fold(data, str(END), t, references=True):
            observed = previous[r["set_code"]]
            value = r["predictions"].get(chosen)
            unavailable = observed["availability"] in (
                "unknown",
                "verified_pre_release",
                "pre-release",
            )
            reference_reason = (
                "No verified release or positive activity in the latest week"
                if unavailable
                else r["reason"]
            )
            forecasts.append(
                {
                    "origin_week": str(END - WEEK),
                    "target_week": str(END),
                    "forecast_origin": str(END) + "T00:00:00Z",
                    "set_code": r["set_code"],
                    "target": t,
                    "coverage": r["coverage"],
                    "latest": None if unavailable else observed["observed"][t],
                    "reference_reason": reference_reason,
                    "method": chosen,
                    "references": r["predictions"],
                    "training": r["train_rows"],
                    "availability": observed["availability"],
                    "reference_status": "Retrospective only"
                    if any(v is not None for v in r["predictions"].values())
                    else "No eligible history",
                    "selection_reason": report[t]["reason"],
                    "prediction": None,
                    "change_pp": None,
                    "status": "insufficient evidence",
                    "reason": r["reason"] or "Retrospective acquisition after forecast cutoff",
                    "calendar_estimate": value,
                    "calendar_change_pp": 100 * (value - r["latest"])
                    if value is not None
                    else None,
                    "batch_id": snapshot["batch_id"],
                    "dataset": "portfolio-v1",
                }
            )
    rows, summary = monitor(strict, snapshot)
    summary.update(
        fields=FIELDS,
        strict_features=sum(None not in vector(r["features"]) for r in strict),
        calendar_rows=sum(not r["reason"] and r["week"] < str(END) for r in data),
        labeled_rows=sum(
            not r["reason"] and all(r["labels"][t] is not None for t in TARGETS) for r in data
        ),
        availability=dict(Counter(r["availability"] for r in strict)),
        coverage=dict(Counter(r["observed"]["status"] for r in strict)),
        zero_counts={
            m: sum(
                r["observed"][m] == 0 and r["availability"] in ("released", "verified_released")
                for r in strict
            )
            for m in a.METRICS
        },
        undefined_counts={m: sum(r["observed"][m] is None for r in strict) for m in a.METRICS},
    )
    write(base / "evaluation.json", report)
    write(base / "forecasts.json", forecasts)
    write(base / "anomalies.json", rows)
    write(base / "monitoring.json", summary)
