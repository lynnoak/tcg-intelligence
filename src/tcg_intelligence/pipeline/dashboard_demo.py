"""Fictional portfolio for the local dashboard only."""

import json
import random
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx

from tcg_intelligence.adapters.card_clients import LimitlessPlay, RequestBudget
from tcg_intelligence.adapters.card_sampling import Pilot
from tcg_intelligence.adapters.portfolio_acquisition import acquire_portfolio
from tcg_intelligence.config import Settings
from tcg_intelligence.storage import ingestion
from tcg_intelligence.storage.artifact_reader import ArtifactBatch
from tcg_intelligence.storage.business_target import open_business_database
from tcg_intelligence.storage.collections import initialize_schema
from tcg_intelligence.storage.mongodb import MongoDatabase
from tcg_intelligence.storage.portfolio_evidence import read_portfolio

from .synthetic import main_counts, synthetic_target

DB = "tcg_intelligence_ingestion_test_dab12026"
RUN = "20260406T000000Z-dab12026"
END = date(2026, 4, 6)
START = END - timedelta(weeks=13)
CONFIG = {
    "version": "fiction-1",
    "seed": 2026,
    "events_per_week": 4,
    "standings": 42,
    "sets": 12,
    "printings_per_set": 16,
    "acquisition_id": RUN,
}
CODES = [f"F{i:02}" for i in range(12)]
RELEASES = {code: START + timedelta(weeks=4 if code == "F11" else 0) for code in CODES}


RUN2 = "20260406T000000Z-dab22026"
DB2 = "tcg_intelligence_ingestion_test_dab22026"
CONFIG2 = {**CONFIG, "version": "fiction-2", "acquisition_id": RUN2}
HASH2 = "660c44e272ccba43f2938018ea87d1a386382523cdcb4b128b01fe58232a45f9"


def _variable_deck(rng: random.Random, w: int) -> dict:
    # Sample membership first, then divide fifteen four-copy slots among five sets.
    weights = [
        9,
        7,
        2 + w,
        16 - w,
        2,
        2,
        14 if w >= 7 else 3,
        15 if w >= 8 else 4,
        8,
        6,
        3,
        5 if w >= 4 else 0,
    ]
    chosen = set()
    while len(chosen) < 5:
        chosen.add(rng.choices(CODES, weights)[0])
    codes = sorted(chosen)
    allocation = {"F00": 3 if w >= 7 else 0.6, "F07": 0.08 if w >= 8 else 2.5}
    slots = {code: 1 for code in codes}
    for _ in range(10):
        allowed = [c for c in codes if slots[c] < (4 if c == "F01" else 6)]
        slots[rng.choices(allowed, [allocation.get(c, 1) for c in allowed])[0]] += 1
    cards = {"pokemon": [], "trainer": [], "energy": []}
    for code, n in slots.items():
        pool = 4 if code == "F01" else 6 if code == "F08" and w >= 8 else 16
        for number in rng.sample(range(1, pool + 1), n):
            category = ("pokemon", "trainer", "energy")[int(code[1:]) % 3]
            cards[category].append(
                {
                    "set": code,
                    "number": f"{number:03}",
                    "count": 4,
                    "name": f"Fable {code} {number}",
                }
            )
    return cards


def directory(*, v2: bool = False) -> Path:
    return (
        Settings().project_root / "data/processed/portfolio" / ("fiction-2" if v2 else "fiction-1")
    )


def _deck(rng: random.Random, w: int) -> dict:
    weights = [
        10,
        7,
        1 + w,
        14 - w,
        1,
        1,
        30 if w == 9 else 4,
        0 if w == 10 else 7,
        7,
        5,
        3,
        5 if w >= 4 else 0,
    ]
    codes = set()
    while len(codes) < 5:
        codes.add(rng.choices(CODES, weights)[0])
    rows = []
    for code in sorted(codes):
        pool = 4 if code == "F01" or (code == "F08" and w >= 8) else 16
        for n in rng.sample(range(1, pool + 1), 3):
            rows.append({"set": code, "number": f"{n:03}", "count": 4, "name": f"Fable {code} {n}"})
    return {"pokemon": rows[:6], "trainer": rows[6:12], "energy": rows[12:]}


def transport(*, v2: bool = False) -> httpx.MockTransport:
    rng = random.Random(CONFIG["seed"])
    missing, sparse = (0, 1) if v2 else (5, 3)
    events = []
    bodies = {}
    for w in range(13):
        for i in range(0 if w == missing else 1 if w == sparse else CONFIG["events_per_week"]):
            key = f"fiction2-{w}-{i}" if v2 else f"fiction-{w}-{i}"
            day = START + timedelta(weeks=w, days=i)
            event = {
                "id": key,
                "game": "PTCG",
                "format": "STANDARD",
                "isOnline": True,
                "date": f"{day}T12:00:00Z",
                "players": CONFIG["standings"],
            }
            events.append(event)
            rows = []
            for rank in range(1, event["players"] + 1):
                row = {"placing": rank}
                if rank <= (4 if w == sparse else 40):
                    row["decklist"] = (_variable_deck if v2 else _deck)(rng, w)
                    if rank == 1:
                        next(group for group in reversed(row["decklist"].values()) if group).pop()
                rows.append(row)
            bodies[f"/api/tournaments/{key}/details"] = event
            bodies[f"/api/tournaments/{key}/standings"] = rows

    def send(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tournaments":
            return httpx.Response(
                200, json=events[::-1] if request.url.params["page"] == "1" else []
            )
        return httpx.Response(200, json=bodies[request.url.path])

    return httpx.MockTransport(send)


def generate(path: Path, *, v2: bool = False) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if path.resolve() != path.absolute() or any(path.iterdir()):
        raise ValueError("Generate only in a new, non-redirected demo directory.")
    with httpx.Client(transport=transport(v2=v2)) as http:
        _, stop = acquire_portfolio(
            LimitlessPlay(RequestBudget(http, maximum=200, timeout=5)),
            Pilot.portfolio(END),
            path / "evidence",
            context="synthetic",
            acquisition_id=RUN2 if v2 else RUN,
            acquired_at=datetime(2026, 4, 6, tzinfo=UTC),
            pages=3,
        )
    if stop:
        raise ValueError(stop)
    (path / "generator.json").write_text(json.dumps(CONFIG2 if v2 else CONFIG), encoding="utf-8")
    (path / "events.json").write_text(
        json.dumps(
            {
                "week_index_base": 0,
                "F00 allocation increase": 7,
                "F06 increase": 7,
                "F07 wider adoption lower allocation": 8,
                "F08 concentration shift": 8,
            }
            if v2
            else {
                "week_index_base": 0,
                "F06 increase": 9,
                "F07 decrease": 10,
                "F08 concentration shift": 8,
            }
        ),
        encoding="utf-8",
    )


def evidence(path: Path, *, v2: bool = False) -> tuple:
    manifest, batch = read_portfolio(path / "evidence")
    if (
        manifest.context != "synthetic"
        or manifest.acquisition_id != (RUN2 if v2 else RUN)
        or manifest.payload_sha256
        != (HASH2 if v2 else "72dcc1409f64b96ec0b52fd87569e8986b30b257e47b46c32dc13ff1fe69ff3d")
        or json.loads((path / "generator.json").read_text(encoding="utf-8"))
        != (CONFIG2 if v2 else CONFIG)
    ):
        raise ValueError("Unexpected demo evidence.")
    return manifest, batch


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["generate", "ingest", "features"])
    parser.add_argument("--fiction-2", action="store_true")
    args = parser.parse_args()
    action, v2 = args.action, args.fiction_2
    db_name, run = (DB2, RUN2) if v2 else (DB, RUN)
    path = directory(v2=v2)
    if action == "generate":
        generate(path, v2=v2)
        return
    _manifest, batch = evidence(path, v2=v2)
    with open_business_database(Settings()) as main_db:
        if action == "ingest":
            db = synthetic_target(main_db, db_name, run, reuse=True)
            initialize_schema(db)
            ingestion.load_batch(db, batch)
            ingestion.verify_batch(db, batch)
            print(db_name, batch.batch_id, main_counts(db))
        else:
            from tcg_intelligence.metrics.intelligence import weekly_features

            rows = weekly_features(
                load_snapshot(main_db, batch, "week", START, END, v2=v2), RELEASES
            )
            (path / "weekly.json").write_text(
                json.dumps(rows, indent=2, allow_nan=False), encoding="utf-8"
            )
            print(len(rows), batch.batch_id)


def load_snapshot(
    main_db: MongoDatabase,
    batch: ArtifactBatch,
    period: str,
    start: date,
    end: date,
    *,
    v2: bool = False,
) -> dict:
    from tcg_intelligence.metrics.adoption import AdoptionQuery, adoption_snapshot

    db = main_db.client[DB2 if v2 else DB]
    if not db.project_metadata.find_one(
        {"_id": "test-owner", "pipeline_workspace_id": RUN2 if v2 else RUN}
    ):
        raise ValueError("Demo database unavailable.")
    result = adoption_snapshot(
        db,
        AdoptionQuery("C2-001", start, end, period=period),
        acquisition_id=RUN2 if v2 else RUN,
        portfolio_coverage=batch.batch.portfolio_coverage,
    )
    if any(
        item["ingestion_batch_id"] != batch.batch_id
        for p in result["periods"]
        for item in p["evidence"]
    ):
        raise ValueError("Demo cohort identity mismatch.")
    result.update(origin="synthetic", batch_id=batch.batch_id, generator=CONFIG2 if v2 else CONFIG)
    return result


if __name__ == "__main__":
    main()
