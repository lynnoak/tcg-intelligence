"""Chronological adoption monitoring over the existing weekly KPI export."""

from collections import defaultdict
from datetime import date
from statistics import median

import numpy as np
from sklearn.ensemble import IsolationForest

from .features import ACTIVE, PEN, SHARE, WEEK

METRICS = (PEN, SHARE, "ADOPT-02")
MAD = "Median / MAD"
FOREST = "Isolation Forest"
METHODS = (MAD, FOREST)
ALERT = "adoption anomaly"
NORMAL = "normal"
HISTORY = "insufficient historical evidence"
COVERAGE = "insufficient current coverage"
MISSING = "missing observation"
UNAVAILABLE = "not yet available"
UNKNOWN = "unknown availability"
UNDEFINED = "undefined metric"
ELIGIBLE = (NORMAL, ALERT)
WINDOW = 8
MIN_HISTORY = 5
MIN_ROWS = 50
MIN_WEEKS = 5
FLOORS = {PEN: 5.0, SHARE: 1.0, "ADOPT-02": 5.0}
Z_THRESHOLD = 3.5
QUANTILE = 0.95
CONFIG = {
    "random_state": 2026,
    "n_estimators": 100,
    "max_samples": "auto",
    "contamination": "auto",
    "n_jobs": 1,
}
QUALITY = {"events": 2, "eligible_decks": 30, "decklist_coverage": 0.8, "structural_coverage": 0.8}


def gate(row: dict) -> str | None:
    obs = row["observed"]
    if not obs["events"] or obs["status"] == "missing":
        return MISSING
    if row["availability"] not in ACTIVE:
        return (
            UNAVAILABLE
            if row["availability"] in ("pre-release", "verified_pre_release")
            else UNKNOWN
        )
    if obs["status"] != "sufficient" or any(
        (obs[k] or 0) < minimum for k, minimum in QUALITY.items()
    ):
        return COVERAGE
    return None


def reference(
    values: list[float], current: float | None, previous: float | None, metric: str
) -> dict:
    center = median(values) if values else None
    mad = median(abs(x - center) for x in values) if values else None
    delta = current - center if current is not None and center is not None else None
    change = 100 * (current - previous) if current is not None and previous is not None else None
    z = delta / (1.4826 * mad) if mad and delta is not None and len(values) >= MIN_HISTORY else None
    if current is None:
        status = UNDEFINED
    elif len(values) < MIN_HISTORY:
        status = HISTORY
    elif mad == 0:
        status = "zero MAD"
    else:
        status = ALERT if abs(z) >= Z_THRESHOLD and abs(100 * delta) >= FLOORS[metric] else NORMAL
    return {
        "current": current,
        "previous": previous,
        "change_pp": change,
        "n": len(values),
        "median": center,
        "mad": mad,
        "deviation_pp": 100 * delta if delta is not None else None,
        "z": z,
        "status": status,
        "direction": None
        if delta is None
        else "up"
        if delta > 0
        else "down"
        if delta < 0
        else "flat",
    }


def anomaly_features(weekly: list[dict]) -> list[dict]:
    """Only ungated past observations enter a set's reference or adjacent change."""
    history = defaultdict(dict)
    output = []
    for row in sorted(weekly, key=lambda r: (r["start"], r["set_code"])):
        day = date.fromisoformat(row["start"])
        code = row["set_code"]
        past = history[code]
        if day in past or day.weekday():
            raise ValueError("Expected distinct Monday set-weeks.")
        obs = row["observed"]
        exclusion = gate(row)
        metrics = {}
        for metric in METRICS:
            dates = [
                d
                for i in range(1, WINDOW + 1)
                if (d := day - i * WEEK) in past and past[d].get(metric) is not None
            ]
            detail = reference(
                [past[d][metric] for d in dates],
                obs[metric],
                past.get(day - WEEK, {}).get(metric),
                metric,
            )
            detail["reference_weeks"] = [str(d) for d in dates]
            if exclusion:
                detail.update(status=exclusion, z=None, change_pp=None, direction=None)
            metrics[metric] = detail
        past[day] = obs if not exclusion else {}
        output.append(
            {
                "week": row["start"],
                "set_code": code,
                "gate": exclusion,
                "availability": row["availability"],
                "coverage": {k: obs[k] for k in (*QUALITY, "status")},
                "evidence": row["evidence"],
                "metrics": metrics,
                "changes": [metrics[m]["change_pp"] for m in METRICS],
            }
        )
    return output


def statistical(row: dict) -> dict:
    details = row["metrics"]
    signals = [m for m, v in details.items() if v["status"] == ALERT]
    scores = [abs(d["z"]) for d in details.values() if d["z"] is not None]
    status = row["gate"] or (
        ALERT
        if signals
        else NORMAL
        if scores
        else UNDEFINED
        if all(v["current"] is None for v in details.values())
        else HISTORY
    )
    return {
        "status": status,
        "score": max(scores, default=None),
        "signals": signals,
        "threshold": Z_THRESHOLD,
    }


def forest_week(train: list[dict], current: list[dict]) -> list[dict]:
    """Score one whole week against a historical in-sample upper-tail heuristic."""
    week = current[0]["week"]
    if any(r["week"] >= week for r in train) or any(r["week"] != week for r in current):
        raise ValueError("Training must precede the entire assessed week.")
    train = [r for r in train if not r["gate"] and None not in r["changes"]]
    n_weeks = len({r["week"] for r in train})
    threshold = None
    scored = {}
    if n_weeks >= MIN_WEEKS and len(train) >= MIN_ROWS:
        x = [r["changes"] for r in train]
        model = IsolationForest(**CONFIG).fit(x)
        threshold = float(np.quantile(-model.score_samples(x), QUANTILE))
        valid = [r for r in current if not r["gate"] and None not in r["changes"]]
        if valid:
            scores = -model.score_samples([r["changes"] for r in valid])
            scored = {r["set_code"]: float(s) for r, s in zip(valid, scores, strict=True)}
    results = []
    for r in current:
        score = scored.get(r["set_code"])
        material = [
            m
            for m, v in zip(METRICS, r["changes"], strict=True)
            if v is not None and abs(v) >= FLOORS[m]
        ]
        status = r["gate"]
        if not status:
            if any(d["current"] is None for d in r["metrics"].values()):
                status = UNDEFINED
            elif score is None:
                status = HISTORY
            else:
                status = ALERT if score > threshold and material else NORMAL
        results.append(
            {
                "status": status,
                "score": score,
                "threshold": threshold,
                "train_rows": len(train),
                "train_weeks": n_weeks,
                "material_changes": material,
                "directions": {
                    m: "up" if r["metrics"][m]["change_pp"] > 0 else "down" for m in material
                },
            }
        )
    return results


def detect(features: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for row in features:
        groups[row["week"]].append(row)
    train = []
    results = []
    for week in sorted(groups):
        current = groups[week]
        for r, forest in zip(current, forest_week(train, current), strict=True):
            results.append({**r, "methods": {MAD: statistical(r), FOREST: forest}})
        train.extend(current)
    return results
