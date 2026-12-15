"""Shared views over published adoption counts. Rates are fractions unless marked pp."""

from datetime import UTC, date, datetime, timedelta
from heapq import nsmallest
from statistics import fmean, pstdev

from .adoption import CARD_METRICS, SET_METRICS, _row


def quality(period: dict) -> dict:
    sample = period["sample"]
    available = period.get("portfolio_coverage", {}).get(
        "available_top64_decklists", sample["available_decklists"]
    )
    coverage = available / sample["standings"] if sample["standings"] else None
    structural = sample["eligible_decks"] / available if available else None
    status = (
        "missing"
        if not sample["events"]
        else "sufficient"
        if (
            sample["events"] >= 2
            and sample["eligible_decks"] >= 30
            and (coverage or 0) >= 0.8
            and (structural or 0) >= 0.8
        )
        else "insufficient"
    )
    return {
        "available": available,
        "standings": sample["standings"],
        "events": sample["events"],
        "eligible_decks": sample["eligible_decks"],
        "decklist_coverage": coverage,
        "structural_coverage": structural,
        "known_set_copies": sample["known_set_copies"],
        "set_assessable_decks": sample["set_assessable_decks"],
        "status": status,
    }


def entities(
    snapshot: dict, cards: bool = False, code: str | None = None, number: str | None = None
) -> list[tuple]:
    keys = set()
    for period in snapshot["periods"]:
        counts = period["counts"]
        keys.update(counts.printing_copies if cards else ((s, None) for s in counts.set_copies))
    return sorted(
        (s, n) for s, n in keys if (not code or s == code) and (not number or n == number)
    )


def values(period: dict, key: tuple) -> dict:
    metrics = CARD_METRICS if key[1] is not None else SET_METRICS
    return {m: _row(m, period["counts"], *key)["value"] for m in metrics}


def explain_set_growth(snapshot: dict, code: str, previous: str, current: str) -> dict:
    """Compare two half-open buckets from the same untruncated cohort snapshot."""
    periods = {p["start"]: p for p in snapshot["periods"]}
    if previous >= current or snapshot["filters"]["period"] not in ("week", "month"):
        raise ValueError("Select ordered weekly or monthly periods.")
    if previous not in periods or current not in periods or not code.strip():
        raise ValueError("Select a source set and two existing period starts.")
    pair = [periods[previous], periods[current]]
    a, b = [p["counts"] for p in pair]
    x, y = a.known_set_copies, b.known_set_copies
    result = {k: v for k, v in snapshot.items() if k != "periods"}
    result.update(
        set_code=code,
        comparison=[
            {
                **{k: v for k, v in p.items() if k not in ("counts", "available_at")},
                "quality": quality(p),
                "share": _row("C2-001", p["counts"], code, None),
            }
            for p in pair
        ],
        contributors=[],
        change_pp=None,
        other_pp=None,
        status="undefined",
    )
    if not x or not y:
        return result
    left, right = a.assessable_printing_copies, b.assessable_printing_copies
    # Compare exact integer cross-products before rounding or converting to pp.
    deltas = (
        (n, right[s, n] * x - left[s, n] * y) for s, n in left.keys() | right.keys() if s == code
    )
    top = nsmallest(5, deltas, key=lambda item: (-abs(item[1]), item[0]))
    change = b.set_copies[code] * x - a.set_copies[code] * y
    result.update(
        status="available",
        change_pp=100 * change / (x * y),
        contributors=[
            {"collector_number": n, "contribution_pp": 100 * d / (x * y)} for n, d in top
        ],
        other_pp=100 * (change - sum(d for _, d in top)) / (x * y),
    )
    return result


def _history(history: list[dict | None]) -> dict:
    features = {}
    for name in (*SET_METRICS, "decklist_coverage", "structural_coverage"):
        series = [r[name] if r else None for r in history[-3:]][::-1]
        series.extend([None] * (3 - len(series)))
        a, b, _ = series
        features[name] = {
            "lags": series,
            "mean3": fmean(series) if None not in series else None,
            "volatility3": pstdev(series) if None not in series else None,
            "change": a - b if a is not None and b is not None else None,
        }
    return features


def weekly_features(
    snapshot: dict,
    releases: dict[str, date | None],
    *,
    calendar_replay: bool = False,
    activity: bool = False,
) -> list[dict]:
    """Use a predeclared universe. Keep descriptive outcomes outside lagged predictors."""
    periods = snapshot["periods"]
    if snapshot["filters"]["period"] != "week":
        raise ValueError("Weekly snapshot required.")
    history = {code: [] for code in releases}
    rows = []
    simulated = snapshot.get("origin") == "synthetic"
    if calendar_replay and snapshot.get("origin") != "real":
        raise ValueError("Calendar replay requires a real snapshot.")
    previous_end = None
    for p in periods:
        start = date.fromisoformat(p["start"])
        end = date.fromisoformat(p["end_exclusive"])
        if start.weekday() or end - start != timedelta(days=7) or previous_end not in (None, start):
            raise ValueError("Expected complete consecutive UTC weeks.")
        previous_end = end
        for code, release in sorted(releases.items()):
            availability = (
                "unknown"
                if release is None
                else "pre-release"
                if release >= end
                else "partial"
                if release > start
                else "released"
            )
            outcome = {**quality(p), **values(p, (code, None))}
            outcome["concentration_copies"] = _row("ADOPT-02", p["counts"], code, None)[
                "denominator"
            ]
            if availability == "pre-release":
                outcome.update(dict.fromkeys(SET_METRICS))
            if activity:
                if simulated:
                    raise ValueError("Activity policy requires real observations.")
                if availability == "released":
                    availability = "verified_released"
                elif availability == "pre-release":
                    availability = "verified_pre_release"
                elif outcome["events"] and (outcome["C2-001"] or 0) > 0:
                    availability = "observed_active"
                else:
                    availability = "unknown"
            cutoff = datetime.combine(start, datetime.min.time(), UTC)
            prior = history[code]
            visible = [r if r and r["available_at"] < cutoff else None for r in prior[-3:]]
            rows.append(
                {
                    "start": p["start"],
                    "end_exclusive": p["end_exclusive"],
                    "set_code": code,
                    "availability": availability,
                    "release_date": release.isoformat() if release else None,
                    "observed_at_latest": p["available_at"].isoformat()
                    if p.get("available_at")
                    else None,
                    "observed": outcome,
                    "features": _history(visible),
                    "as_of_exclusive": cutoff.isoformat(),
                    "timing": "calendar replay"
                    if calendar_replay
                    else "simulated"
                    if simulated
                    else "observed",
                    "evidence": p["evidence"],
                    "cohort": {
                        k: v for k, v in snapshot.items() if k not in ("periods", "limitations")
                    },
                }
            )
            ready = p.get("available_at")
            prior.append(
                {
                    **outcome,
                    "available_at": datetime.combine(end, datetime.min.time(), UTC)
                    - timedelta(microseconds=1)
                    if simulated or calendar_replay
                    else ready,
                }
                if availability in ("released", "verified_released", "observed_active")
                and outcome["status"] == "sufficient"
                and (simulated or ready is not None)
                else None
            )
    return rows
