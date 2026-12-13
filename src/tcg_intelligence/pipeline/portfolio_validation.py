"""Focused synthetic end-to-end check for the minimized portfolio workflow."""

from datetime import UTC, date, datetime
from pathlib import Path
from unittest.mock import patch

import httpx

from tcg_intelligence.adapters.card_clients import LimitlessPlay, RequestBudget
from tcg_intelligence.adapters.card_sampling import Pilot
from tcg_intelligence.adapters.portfolio_acquisition import acquire_portfolio
from tcg_intelligence.metrics.adoption import METRICS, AdoptionQuery, query_adoption
from tcg_intelligence.storage import ingestion
from tcg_intelligence.storage.business_target import new_synthetic_database
from tcg_intelligence.storage.collections import initialize_schema
from tcg_intelligence.storage.mongodb import DatabaseCheckError, MongoDatabase
from tcg_intelligence.storage.portfolio_evidence import read_portfolio

from .synthetic import main_counts

ACQUIRED = datetime(2026, 1, 5, tzinfo=UTC)
RUN = "20260105T000000Z-abcd0064"


def _deck(*entries: tuple[str, str, int]) -> dict:
    return {
        "pokemon": [
            {"set": code, "number": number, "count": amount, "name": "Synthetic card"}
            for code, number, amount in entries
        ],
        "trainer": [],
        "energy": [],
    }


def fixture_transport() -> httpx.MockTransport:
    """Supply raw API-like synthetic examples, including private-looking fields."""

    def event(key: str, day: int, players: int) -> dict:
        return {
            "id": key,
            "game": "PTCG",
            "format": "STANDARD",
            "isOnline": True,
            "date": f"2026-01-{day:02d}T00:00:00Z",
            "players": players,
        }

    large, small = event("large", 3, 73), event("small", 2, 2)
    rows = [
        {
            "placing": rank,
            "player": "private-fixture-player",
            "name": "private-fixture-name",
            "country": "ZZ",
        }
        for rank in range(70, 0, -1)
    ]
    by_rank = {row["placing"]: row for row in rows}
    by_rank[1]["decklist"] = _deck(
        ("TEST", "001", 4), ("TEST", "001", 2), ("TEST", "002", 4), ("OTHER", "010", 50)
    )
    by_rank[3]["decklist"] = {}
    by_rank[65]["decklist"] = _deck(("OUTSIDE", "999", 60))
    rows.extend([{"placing": 4}, {"placing": None}, {"placing": True}])
    bodies = {
        "/api/tournaments/large/details": large,
        "/api/tournaments/small/details": small,
        "/api/tournaments/large/standings": rows,
        "/api/tournaments/small/standings": [
            {"placing": 1, "decklist": _deck(("OTHER", "010", 60))},
            {"placing": 2},
        ],
    }

    def send(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tournaments":
            return httpx.Response(
                200, json=[large, small] if request.url.params["page"] == "1" else []
            )
        return httpx.Response(200, json=bodies[request.url.path])

    return httpx.MockTransport(send)


def generate_fixture(directory: Path) -> None:
    """Exercise acquisition and minimization through the documented client paths."""
    with httpx.Client(transport=fixture_transport()) as http:
        api = LimitlessPlay(RequestBudget(http, maximum=20, timeout=5))
        _, stop = acquire_portfolio(
            api,
            Pilot.portfolio(date(2026, 1, 5)),
            directory,
            context="synthetic",
            acquisition_id=RUN,
            acquired_at=ACQUIRED,
            pages=3,
        )
    if stop:
        raise ValueError("Synthetic acquisition did not complete.")


def validate_pipeline(main: MongoDatabase, name: str, directory: Path) -> dict:
    """Validate publication, failure recovery, replay and all six metrics."""
    before = main_counts(main)
    manifest, artifact = read_portfolio(directory)
    if manifest.context != "synthetic" or manifest.acquisition_id != RUN:
        raise ValueError("Live validation requires the built-in synthetic acquisition.")
    db = new_synthetic_database(main, name)
    schema = initialize_schema(db)
    with patch.object(
        ingestion,
        "verify_batch",
        side_effect=DatabaseCheckError("Controlled portfolio interruption."),
    ):
        try:
            ingestion.load_batch(db, artifact)
        except DatabaseCheckError as error:
            if str(error) != "Controlled portfolio interruption.":
                raise
        else:
            raise RuntimeError("The synthetic interruption did not execute.")
    run = db.ingestion_runs.find_one({"_id": artifact.batch_id})
    if run["status"] != "failed" or ingestion.select_observations(
        db, portfolio=True, acquisition_id=RUN
    ):
        raise RuntimeError("A failed batch became analytically visible.")
    recovery = ingestion.load_batch(db, artifact)
    proof = ingestion.verify_batch(db, artifact)
    before_replay = main_counts(db)
    replay = ingestion.load_batch(db, artifact)
    if (
        before_replay != main_counts(db)
        or before != main_counts(main)
        or any(
            row["inserted"] or row["modified"] or row["projection_modified"]
            for row in replay["write_results"].values()
        )
        or ingestion.select_observations(db)
        or len(ingestion.select_observations(db, portfolio=True, acquisition_id=RUN)) != 2
    ):
        raise RuntimeError("Replay, scope isolation or database counts failed verification.")
    expected = {
        "C1-001": (1, 2),
        "C1-002": (6, None),
        "C1-003": (6, 1),
        "C2-002": (1, 2),
        "C2-001": (10, 120),
        "ADOPT-02": (10, 10),
    }
    metrics = {}
    coverage = {}
    for key in METRICS:
        result = query_adoption(
            db,
            AdoptionQuery(
                key,
                manifest.start,
                manifest.end_exclusive,
                set_code="TEST",
                collector_number="001" if key.startswith("C1-") else None,
            ),
            acquisition_id=RUN,
            portfolio_coverage=artifact.batch.portfolio_coverage,
        )
        period = result["periods"][0]
        row = period["results"][0]
        if (row["numerator"], row["denominator"]) != expected[key]:
            raise RuntimeError("Synthetic metric disagrees with the hand-checked result.")
        metrics[key] = row
        coverage = period["portfolio_coverage"]
    return {
        "database": name,
        "request_attempts": len(manifest.requests),
        "schema": schema,
        "controlled_failure_visible": 0,
        "recovery": recovery["write_results"],
        "replay": replay["write_results"],
        "read_back": proof,
        "collections": before_replay,
        "coverage": coverage,
        "metrics": metrics,
    }
