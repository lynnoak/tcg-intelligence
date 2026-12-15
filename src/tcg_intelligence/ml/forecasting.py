"""Shared models fitted on complete past weeks only."""

from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import PEN, SHARE

LAST = "Last Value"
MEAN = "Three-week Moving Average"
RIDGE = "Ridge"
METHODS = (LAST, MEAN, RIDGE)
ALPHA = 1.0


def fit(train: list[dict], target: str) -> Pipeline | None:
    if len(train) < 30 or len({r["week"] for r in train}) < 3:
        return None
    model = Pipeline([("scale", StandardScaler()), ("ridge", Ridge(alpha=ALPHA, solver="svd"))])
    return model.fit([r["x"] for r in train], [r["labels"][target] for r in train])


def constrain(raw: list[float], target: str, complete: bool) -> list:
    clipped = [min(1.0, max(0.0, float(v))) for v in raw]
    if complete and target == SHARE:
        total = sum(clipped)
        return [v / total for v in clipped] if total else [None] * len(raw)
    return clipped


def fold(data: list[dict], week: str, target: str, *, references: bool = False) -> list[dict]:
    """Apply a common complete-history policy even to the simpler baselines."""
    train = [
        r for r in data if r["week"] < week and not r["reason"] and r["labels"][target] is not None
    ]
    test = [r for r in data if r["week"] == week]
    eligible = [r for r in test if not r["reason"]]
    model = fit(train, target)
    complete = (
        bool(test)
        and len(eligible) == len(test)
        and all(r.get("complete_universe", True) for r in test)
    )
    latest, mean = (0, 2) if target == PEN else (3, 4)
    raw = {LAST: [r["x"][latest] for r in eligible], MEAN: [r["x"][mean] for r in eligible]}
    if model is not None and eligible:
        raw[RIDGE] = model.predict([r["x"] for r in eligible]).tolist()
    forecasts = {
        name: dict(
            zip([r["set_code"] for r in eligible], constrain(vals, target, complete), strict=True)
        )
        for name, vals in raw.items()
    }
    result = []
    for row in test:
        code = row["set_code"]
        pred = {name: forecasts.get(name, {}).get(code) for name in METHODS}
        if references and row["coverage"]["status"] == "sufficient":
            pred[LAST] = row["x"][latest]
            pred[MEAN] = row["x"][mean]
        result.append(
            {
                **{k: row[k] for k in ("set_code", "week", "origin", "coverage", "reason")},
                "target": target,
                "latest": row["x"][latest],
                "actual": row["labels"][target],
                "train_rows": len(train),
                "train_weeks": len({r["week"] for r in train}),
                "complete_universe": complete,
                "predictions": pred,
            }
        )
    return result
