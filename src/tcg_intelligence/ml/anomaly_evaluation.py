"""Event matching is downstream of detection. Unlabeled observations are not negatives."""

from collections import Counter
from copy import deepcopy
from datetime import date, timedelta

from tcg_intelligence.pipeline.dashboard_demo import START

from .anomaly import (
    ALERT,
    ELIGIBLE,
    FOREST,
    MAD,
    METHODS,
    METRICS,
    anomaly_features,
    forest_week,
    gate,
    statistical,
)


def events(annotations: dict) -> dict:
    base = annotations["week_index_base"]
    return {
        (name.split()[0], str(START + timedelta(weeks=index - base))): name
        for name, index in annotations.items()
        if name != "week_index_base"
    }


def summarize(rows: list[dict], labels: dict, method: str) -> dict:
    weekly = []
    outcomes = []
    counts = Counter()
    for week in sorted({r["week"] for r in rows}):
        group = [r for r in rows if r["week"] == week]
        counts.update(r["methods"][method]["status"] for r in group)
        hits = eligible = other = assessable = 0
        for r in group:
            status = r["methods"][method]["status"]
            valid = status in ELIGIBLE
            eligible += valid
            label = labels.get((r["set_code"], week))
            if label:
                outcome = "excluded" if not valid else "hit" if status == ALERT else "miss"
                outcomes.append(
                    {
                        "week": week,
                        "event": label,
                        "outcome": outcome,
                        "status": status,
                        "delay_weeks": 0 if outcome == "hit" else None,
                    }
                )
                assessable += valid
                hits += status == ALERT
            else:
                other += status == ALERT
        forest = group[0]["methods"][FOREST]
        weekly.append(
            {
                "week": week,
                "eligible": eligible,
                "alerts": hits + other,
                "unannotated_alerts": other,
                "assessable": assessable,
                "hits": hits,
                **(
                    {k: forest[k] for k in ("train_rows", "train_weeks", "threshold")}
                    if method == FOREST
                    else {}
                ),
            }
        )
    totals = {
        k: sum(r[k] for r in weekly)
        for k in ("eligible", "alerts", "unannotated_alerts", "assessable", "hits")
    }
    n = totals["assessable"]
    unmarked = totals["eligible"] - n
    return {
        **totals,
        "weeks": sum(r["eligible"] > 0 for r in weekly),
        "annotated": len(outcomes),
        "misses": n - totals["hits"],
        "recall": totals["hits"] / n if n else None,
        "precision": None,
        "f1": None,
        "unannotated_rows": unmarked,
        "unannotated_rate": totals["unannotated_alerts"] / unmarked if unmarked else None,
        "statuses": dict(counts),
        "events": outcomes,
        "weekly": weekly,
    }


def evaluate(rows: list[dict], annotations: dict) -> dict:
    labels = events(annotations)
    paired = [r for r in rows if all(r["methods"][m]["status"] in ELIGIBLE for m in METHODS)]
    return {
        "primary": {m: summarize(rows, labels, m) for m in METHODS},
        "paired": {m: summarize(paired, labels, m) for m in METHODS},
        "both_alert": sum(all(r["methods"][m]["status"] == ALERT for m in METHODS) for r in paired),
    }


def stress_test(weekly: list[dict]) -> dict:
    """Independent derived-feature probes at the last origin, never published as observations."""
    last = max(r["start"] for r in weekly)
    history = [r for r in weekly if r["start"] < last]
    training = anomaly_features(history)
    prior_week = str(date.fromisoformat(last) - timedelta(days=7))
    previous = {
        r["set_code"]: r["observed"]
        for r in history
        if r["start"] == prior_week
        and not gate(r)
        and all(r["observed"][m] is not None for m in METRICS)
    }
    eligible = [
        r
        for r in weekly
        if r["start"] == last
        and not gate(r)
        and r["set_code"] in previous
        and all(r["observed"][m] is not None for m in METRICS)
    ]
    if not eligible:
        return {}
    output = {}
    for name, sign in (("repeat prior", 0), ("joint rise", 1), ("joint fall", -1)):
        altered = deepcopy(eligible)
        for r in altered:
            for m, shift in zip(METRICS, (0.20, 0.04, 0.20), strict=True):
                value = previous[r["set_code"]][m] + sign * shift
                r["observed"][m] = min(1.0, max(0.0, value))
        current = [r for r in anomaly_features(history + altered) if r["week"] == last]
        stats = [statistical(r) for r in current]
        forests = forest_week(training, current)
        output[name] = {
            method: {
                "eligible": sum(v["status"] in ELIGIBLE for v in group),
                "alerts": sum(v["status"] == ALERT for v in group),
            }
            for method, group in ((MAD, stats), (FOREST, forests))
        }
    return output
