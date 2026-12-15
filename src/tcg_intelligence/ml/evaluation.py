"""Paired walk-forward scores and development-only selection."""

from math import sqrt
from statistics import fmean

from .features import TARGETS
from .forecasting import LAST, MEAN, METHODS, RIDGE, fold


def direction(delta: float) -> int:
    return 0 if abs(delta) <= 0.005 + 1e-12 else 1 if delta > 0 else -1


def _rank(rows: list[dict], method: str) -> float | None:
    if len(rows) < 6 or sum(r["actual"] > r["latest"] for r in rows) < 3:
        return None

    def top(name: str) -> set:
        def key(r: dict) -> tuple:
            value = r["actual"] if name == "actual" else r["predictions"][name]
            return (round(r["latest"] - value, 12), r["set_code"])

        return {r["set_code"] for r in sorted(rows, key=key)[:3]}

    return len(top(method) & top("actual")) / 3


def scores(rows: list[dict]) -> list[dict]:
    shared = [r for r in rows if r["actual"] is not None and None not in r["predictions"].values()]
    weeks = sorted({r["week"] for r in shared})
    output = []
    for name in METHODS:
        errors = [100 * (r["predictions"][name] - r["actual"]) for r in shared]
        correct = [
            direction(r["predictions"][name] - r["latest"]) == direction(r["actual"] - r["latest"])
            for r in shared
        ]
        ranks = [_rank([r for r in shared if r["week"] == w], name) for w in weeks]
        valid = [v for v in ranks if v is not None]
        output.append(
            {
                "method": name,
                "train_min": min(r["train_rows"] for r in rows),
                "train_max": max(r["train_rows"] for r in rows),
                "available": sum(r["predictions"][name] is not None for r in rows),
                "requested": len(rows),
                "rows": len(shared),
                "sets": len({r["set_code"] for r in shared}),
                "weeks": len(weeks),
                "mae_pp": fmean(map(abs, errors)) if errors else None,
                "rmse_pp": sqrt(fmean(e * e for e in errors)) if errors else None,
                "direction": fmean(correct) if correct else None,
                "top3": fmean(valid) if valid else None,
                "ranking_weeks": len(valid),
            }
        )
    for r in output:
        r["gain_vs_last_pp"] = output[0]["mae_pp"] - r["mae_pp"] if shared else None
    return output


def select(dev: list[dict]) -> tuple[str | None, str]:
    if len({r["week"] for r in dev}) != 3:
        return None, "Need three development weeks."
    metrics = {r["method"]: r for r in scores(dev)}
    if metrics[RIDGE]["weeks"] < 3:
        return None, "Insufficient paired development evidence."
    best = min((LAST, MEAN), key=lambda name: metrics[name]["mae_pp"])
    wins = 0
    for week in sorted({r["week"] for r in dev}):
        errors = {s["method"]: s["mae_pp"] for s in scores([r for r in dev if r["week"] == week])}
        wins += errors[RIDGE] < errors[best]
    a, b = metrics[RIDGE], metrics[best]
    if wins >= 2 and a["mae_pp"] <= 0.95 * b["mae_pp"] and a["rmse_pp"] <= b["rmse_pp"]:
        return (
            RIDGE,
            f"At least 5% lower development MAE than {best}, {wins}/3 weekly wins and no RMSE increase.",
        )
    return (
        best,
        f"Lowest baseline development MAE. Ridge won {wins}/3 weeks and did not meet all improvement criteria.",
    )


def evaluate(data: list[dict]) -> dict:
    weeks = sorted({r["week"] for r in data})
    if len(weeks) != 14:
        raise ValueError("Expected 13 observation weeks plus one forecast.")
    report = {}
    for target in TARGETS:
        result = {}
        for phase, dates in (("development", weeks[8:11]), ("final", weeks[11:13])):
            predictions = [r for w in dates for r in fold(data, w, target)]
            if phase == "development":
                result["selected"], result["reason"] = select(predictions)
            result[phase] = {
                "metrics": scores(predictions),
                "weekly": {w: scores([r for r in predictions if r["week"] == w]) for w in dates},
                "predictions": predictions,
            }
        report[target] = result
    return report
