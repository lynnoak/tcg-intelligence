"""Strict projection of simulated weekly snapshots onto forecasting rows."""

from datetime import date, timedelta

from tcg_intelligence.metrics.intelligence import _history

ACTIVE = ("released", "verified_released", "observed_active")
PEN = "C2-002"
SHARE = "C2-001"
TARGETS = (PEN, SHARE)
FIELDS = (
    "penetration_lag1",
    "penetration_lag2",
    "penetration_mean3",
    "share_lag1",
    "share_mean3",
    "concentration_lag1",
)
WEEK = timedelta(days=7)


def vector(features: dict) -> list:
    p, s = features[PEN], features[SHARE]
    return [*p["lags"][:2], p["mean3"], s["lags"][0], s["mean3"], features["ADOPT-02"]["lags"][0]]


def project(rows: list[dict], *, calendar_replay: bool = False) -> list[dict]:
    """Append one unlabeled target week without acquiring or imputing observations."""
    if not rows:
        raise ValueError("Missing weekly history.")
    weeks = sorted({date.fromisoformat(r["start"]) for r in rows})
    cohort = rows[0]["cohort"]["batch_id"]
    codes = sorted(r["set_code"] for r in rows if r["start"] == str(weeks[0]))
    lookup = {(date.fromisoformat(r["start"]), r["set_code"]): r for r in rows}
    if (
        len(lookup) != len(rows)
        or len(rows) != len(codes) * len(weeks)
        or any(d.weekday() or d != weeks[0] + i * WEEK for i, d in enumerate(weeks))
    ):
        raise ValueError("Require one row per set per consecutive UTC week.")
    output = []
    history = {c: [] for c in codes}
    for day in [*weeks, weeks[-1] + WEEK]:
        for code in codes:
            current = lookup.get((day, code))
            previous = lookup.get((day - WEEK, code))
            lagged = vector(_history(history[code]))
            if current:
                if (
                    current["timing"] != ("calendar replay" if calendar_replay else "simulated")
                    or (calendar_replay and current["cohort"].get("origin") != "real")
                    or current["end_exclusive"] != str(day + WEEK)
                    or current["as_of_exclusive"] != str(day) + "T00:00:00+00:00"
                    or current["cohort"]["batch_id"] != cohort
                    or vector(current["features"]) != lagged
                ):
                    raise ValueError("Unexpected cohort, timing or historical features.")
                lagged = vector(current["features"])
                obs = current["observed"]
                availability = current["availability"]
            elif day <= weeks[-1]:
                raise ValueError("Set universe changed.")
            else:
                obs = None
                availability = previous["availability"]
            prior = previous["observed"] if previous else {}
            reason = None
            if availability not in ACTIVE and availability != "unknown":
                reason = availability
            elif availability in ("unknown", "observed_active") and (
                not previous or previous["availability"] not in ACTIVE
            ):
                # Only earlier activity can support a forecast. Current activity gates labels only.
                reason = availability
            elif not previous or prior["status"] != "sufficient":
                reason = "stale or insufficient previous week"
            elif None in lagged:
                reason = "incomplete calendar history or undefined KPI"
            valid = obs is not None and availability in ACTIVE and obs["status"] == "sufficient"
            output.append(
                {
                    "week": str(day),
                    "origin": str(day - WEEK),
                    "set_code": code,
                    "x": lagged,
                    "coverage": {
                        k: prior.get(k)
                        for k in (
                            "events",
                            "eligible_decks",
                            "decklist_coverage",
                            "structural_coverage",
                            "status",
                        )
                    },
                    "reason": reason,
                    "availability": availability,
                    "labels": {t: obs[t] if valid else None for t in TARGETS},
                }
            )
            history[code].append(obs if valid else None)
    return output
