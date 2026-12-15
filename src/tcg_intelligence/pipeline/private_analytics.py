"""Read the published private cohort and build isolated, local-only analytical files."""

import itertools
from collections import Counter
from datetime import date, timedelta
from math import isclose
from pathlib import Path

from tcg_intelligence.config import Settings
from tcg_intelligence.metrics.adoption import AdoptionQuery, adoption_snapshot
from tcg_intelligence.metrics.intelligence import (
    entities,
    explain_set_growth,
    quality,
    values,
    weekly_features,
)
from tcg_intelligence.ml.artifacts import digest, read, write
from tcg_intelligence.storage.business_target import open_business_database
from tcg_intelligence.storage.portfolio_evidence import read_portfolio
from tcg_intelligence.storage.retention import RESEARCH

from .research import END, FILE_LIMIT, START, paths, size

SCHEMA = "private-portfolio-v1/1"
OUTPUTS = (
    "features.json",
    "weekly.json",
    "calendar.json",
    "evaluation.json",
    "forecasts.json",
    "anomalies.json",
    "monitoring.json",
    "analytics.json",
)


def source_info(settings: Settings, *, enriched: bool = True) -> dict:
    if settings.data_use_policy != RESEARCH:
        raise ValueError("Select private local research explicitly.")
    directory, base = paths(settings)
    if base.resolve() != base or directory.resolve() != directory:
        raise ValueError("Unexpected research path.")
    source = read(directory / "manifest.json")
    execution = read(base / "execution.json")
    published = read(base / "publication.json")
    if (
        source["context"] != "real"
        or not source["observation_complete"]
        or source["start"] != str(START)
        or source["end_exclusive"] != str(END)
        or execution["policy"] != RESEARCH
        or published["policy"] != RESEARCH
        or published["database"] != "tcg_intelligence"
        or execution["acquisition_id"] != source["acquisition_id"]
        or published["cohort"] != source["acquisition_id"]
        or execution["payload_sha256"] != source["payload_sha256"]
        or digest(directory / "observations.json") != source["payload_sha256"]
        or digest(base / "catalog.json") != execution["catalog_sha256"]
    ):
        raise ValueError("Incompatible private evidence.")
    extra = {}
    if enriched:
        from .catalog_refresh import location

        root = location(settings)
        extra = {
            "version": "catalog-v2",
            "enrichment": digest(root / "catalog.json"),
            "ledger": digest(root / "requests.json"),
        }
    return {
        **extra,
        "schema": SCHEMA,
        "policy": RESEARCH,
        "origin": "real",
        "batch_id": published["batch_id"],
        "acquisition_id": published["cohort"],
        "source_digest": digest(directory / "manifest.json"),
        "catalog_digest": execution["catalog_sha256"],
        "payload": source["payload_sha256"],
        "execution": digest(base / "execution.json"),
    }


def metadata(base: Path) -> tuple[dict, dict, dict]:
    if base.name == "catalog-v2":
        manifest = read(base / "analysis_manifest.json")["identity"]
        if manifest.get("enrichment") != digest(base / "catalog.json") or manifest.get(
            "ledger"
        ) != digest(base / "requests.json"):
            raise ValueError("Stale catalog metadata.")
    return _metadata(base)


def _metadata(base: Path) -> tuple[dict, dict, dict]:
    names, dates, cards = {}, {}, {}
    for r in read(base / "catalog.json")["matches"]:
        code = r["source_set_code"]
        names[code] = r["set_name"]
        if r["release_date"]:
            dates[code] = date.fromisoformat(r["release_date"])
        if r["status"] in ("exact", "numeric-padding") and r["card_name"]:
            cards[code, r["original_number"]] = r["card_name"]
    return names, dates, cards


def load_private(
    settings: Settings, info: dict, coverage: dict, period: str, start: date, end: date
) -> dict:
    if (
        settings.data_use_policy != RESEARCH
        or info["origin"] != "real"
        or not START <= start < end <= END
    ):
        raise ValueError("Outside authorized research cohort.")
    with open_business_database(settings) as db:
        if db.name != "tcg_intelligence" or db.client.address != ("127.0.0.1", 27018):
            raise ValueError("Unexpected private database.")
        snap = adoption_snapshot(
            db,
            AdoptionQuery("C2-001", start, end, period=period),
            acquisition_id=info["acquisition_id"],
            portfolio_coverage=coverage,
        )
    group_ids = set()
    for p in snap["periods"]:
        for item in p["evidence"]:
            if (
                item["ingestion_batch_id"] != info["batch_id"]
                or item["acquisition_run_id"] != info["acquisition_id"]
            ):
                raise ValueError("Published cohort mismatch.")
            group_ids.add(item["observation_group_id"])
    if start == START and end == END and group_ids != set(coverage):
        raise ValueError("Missing or unexpected observation groups.")
    snap.update(origin="real", batch_id=info["batch_id"], policy=RESEARCH)
    return snap


def verify_outputs(settings: Settings, info: dict) -> Path:
    base = paths(settings)[1]
    if info.get("version") == "catalog-v2":
        base = base / "catalog-v2"
    manifest = read(base / "analysis_manifest.json")
    if (
        settings.data_use_policy != RESEARCH
        or info.get("origin") != "real"
        or manifest["identity"] != info
        or any(digest(base / n) != manifest["hashes"][n] for n in OUTPUTS)
    ):
        raise ValueError("Incompatible real analytical artifacts.")
    monitoring = read(base / "monitoring.json")
    forecasts = read(base / "forecasts.json")
    if (
        monitoring.get("origin") != "real"
        or monitoring.get("batch_id") != info["batch_id"]
        or not forecasts
        or any(
            r.get("dataset") != "portfolio-v1" or r.get("batch_id") != info["batch_id"]
            for r in forecasts
        )
    ):
        raise ValueError("Mixed model cohorts.")
    return base


def describe(snapshot: dict) -> list:
    keys = entities(snapshot) + entities(snapshot, True)
    return [
        {
            "start": p["start"],
            "end": p["end_exclusive"],
            "coverage": quality(p),
            "completion": p["sample"]["completion_status"],
            "rows": [{"set": k[0], "number": k[1], **values(p, k)} for k in keys],
        }
        for p in snapshot["periods"]
    ]


def independently_check(observations: dict, period: dict) -> None:
    """Recount eligible source entries independently of the MongoDB KPI projection."""
    copies, card_decks, set_copies, set_decks = Counter(), Counter(), Counter(), Counter()
    n = 0
    for event in observations["events"]:
        for s in event["standings"]:
            if s["deck_state"] != "eligible":
                continue
            n += 1
            rows = s["cards"]
            keys = [(r["set_code"], r["collector_number"]) for r in rows]
            if all(k[0] for k in keys):
                set_decks.update({k[0] for k in keys})
            for k, r in zip(keys, rows, strict=True):
                if k[0]:
                    set_copies[k[0]] += r["quantity"]
            if all(c and num for c, num in keys):
                card_decks.update(set(keys))
                for k, r in zip(keys, rows, strict=True):
                    copies[k] += r["quantity"]
    counts = period["counts"]
    if (
        counts.eligible,
        counts.printing_copies,
        counts.printing_inclusion,
        counts.set_copies,
        counts.set_inclusion,
    ) != (n, copies, card_decks, set_copies, set_decks):
        raise ValueError("Independent source reconciliation failed.")
    if counts.printing_decks == n and n:
        for code in set_copies:
            top = sum(sorted([q for (c, _), q in copies.items() if c == code], reverse=True)[:5])
            if not isclose(values(period, (code, None))["ADOPT-02"], top / set_copies[code]):
                raise ValueError("Concentration mismatch.")


def weekly_audit(directory: Path, base: Path) -> dict:
    manifest = read(directory / "manifest.json")
    events = read(directory / "observations.json")["events"]
    audit = read(base / "execution.json")["weekly"]
    for start, week in audit.items():
        end = str(date.fromisoformat(start) + timedelta(days=7))
        candidates = [c for c in manifest["candidates"] if start <= c["scheduled_start"][:10] < end]
        included = [e for e in events if start <= e["scheduled_start"][:10] < end]
        states = Counter(s["deck_state"] for e in included for s in e["standings"])
        inspected = sum(c["outcome"] != "uninspected" for c in candidates)
        week.update(
            inspected=inspected,
            online=len(included),
            excluded=inspected - len(included),
            uninspected=len(candidates) - inspected,
            observed=sum(e["observed_standings"] for e in included),
            top64=states.total(),
            available=states["eligible"] + states["invalid"],
            eligible=states["eligible"],
            missing=states["missing"],
            invalid=states["invalid"],
        )
    return audit


def growth_checks(snapshot: dict) -> list:
    output = []
    periods = snapshot["periods"]
    for a, b in itertools.pairwise(periods):
        for code, _ in entities(snapshot):
            r = explain_set_growth(snapshot, code, a["start"], b["start"])
            if r["change_pp"] is None:
                continue
            previous, current = [p["share"]["value"] for p in r["comparison"]]
            if not isclose(
                sum(c["contribution_pp"] for c in r["contributors"]) + r["other_pp"],
                100 * (current - previous),
                abs_tol=1e-10,
            ):
                raise ValueError("Growth reconciliation failed.")
            output.append((abs(r["change_pp"]), code, a["start"], b["start"]))
    return [
        explain_set_growth(snapshot, code, a, b)
        for _, code, a, b in sorted(output, reverse=True)[:3]
    ]


def build(settings: Settings) -> None:
    from .catalog_refresh import enrich, location
    from .private_models import experiment

    original = source_info(settings, enriched=False)
    verify_outputs(settings, original)
    root = location(settings)
    enrich(root)
    info = source_info(settings)
    directory, base = paths(settings)
    _, batch = read_portfolio(directory)
    if batch.batch_id != info["batch_id"]:
        raise ValueError("Batch identity mismatch.")
    coverage = batch.batch.portfolio_coverage
    snapshots = {
        kind: load_private(settings, info, coverage, kind, START, END)
        for kind in ("total", "week", "month")
    }
    independently_check(read(directory / "observations.json"), snapshots["total"]["periods"][0])
    weekly = snapshots["week"]
    report = {k: describe(v) for k, v in snapshots.items()}
    report.update(
        identity=original, audit=weekly_audit(directory, base), growth=growth_checks(weekly)
    )
    import json

    if json.loads(json.dumps(report)) != read(base / "analytics.json"):
        raise ValueError("Descriptive analytics or source cohort changed.")
    write(root / "analytics.json", report)
    _, dates, _ = _metadata(root)
    universe = {code: dates.get(code) for code, _ in entities(weekly)}
    for active, folder in [(False, root / "release-only"), (True, root)]:
        folder.mkdir(exist_ok=True)
        strict = weekly_features(weekly, universe, activity=active)
        replay = weekly_features(weekly, universe, calendar_replay=True, activity=active)
        write(folder / "weekly.json", strict)
        write(folder / "calendar.json", replay)
        experiment(folder, weekly, strict, replay)
        if not active:
            write(
                folder / "manifest.json",
                {
                    "identity": info,
                    "policy": "release-only",
                    "hashes": {n: digest(folder / n) for n in OUTPUTS if n != "analytics.json"},
                },
            )
    if size(base, directory) > FILE_LIMIT:
        raise ValueError("Artifact budget exceeded.")
    write(
        root / "analysis_manifest.json",
        {"identity": info, "hashes": {n: digest(root / n) for n in OUTPUTS}},
    )
    verify_outputs(settings, info)
    print(info["batch_id"], len(strict), "set-weeks", size(directory, base), "bytes")


if __name__ == "__main__":
    build(Settings())
