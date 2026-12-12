"""Exercise the MongoDB loader on generated fixtures in an isolated local database."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from pydantic import ValidationError
from pymongo.errors import OperationFailure, PyMongoError

from tcg_intelligence.adapters.limitless import BASE_URL
from tcg_intelligence.config import Settings
from tcg_intelligence.normalization.workflow import write_normalization
from tcg_intelligence.storage import ingestion
from tcg_intelligence.storage.artifact_reader import ArtifactBatch, Document, read_artifacts
from tcg_intelligence.storage.business_target import new_synthetic_database, open_business_database
from tcg_intelligence.storage.collections import initialize_schema
from tcg_intelligence.storage.inspection import inspect_observations
from tcg_intelligence.storage.mongodb import DatabaseCheckError, MongoDatabase, safe_diagnostic


def _fixture(raw: Path, day: int, *, newer: bool) -> str:
    run = f"202601{day:02d}T000000Z-abcd1234"
    moment = f"2026-01-{day:02d}T00:00:00Z"
    detail = {
        "id": "synthetic-event",
        "game": "PTCG",
        "name": "Synthetic revised" if newer else "Synthetic original",
        "format": "STANDARD",
        "date": moment,
        "players": 2,
        "isOnline": True,
    }
    standing = {
        "placing": 1,
        "deck": {"id": "sample-archetype"},
        "decklist": {
            "pokemon": [
                {
                    "set": "TEST",
                    "number": "001a",
                    "name": "Synthetic newer" if newer else "Synthetic older",
                    "count": 60,
                }
            ],
            "trainer": [],
            "energy": [],
        },
    }
    inputs = {
        "games.json": ("/games", [{"id": "PTCG", "name": "Synthetic game"}]),
        "tournaments.json": ("/tournaments?game=PTCG&limit=1", [detail]),
        "tournament_details/synthetic-event.json": ("/tournaments/synthetic-event/details", detail),
        "standings/synthetic-event.json": (
            "/tournaments/synthetic-event/standings",
            [
                standing,
                {**standing, "placing": None} if newer else {"placing": None},
            ],
        ),
    }
    directory = raw / run
    requests = []
    for filename, (route, payload) in inputs.items():
        path = directory / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        body = json.dumps(payload).encode()
        path.write_bytes(body)
        requests.append(
            {
                "url": BASE_URL + route,
                "file": filename,
                "status": 200,
                "utc": moment,
                "params": {"game": "PTCG", "limit": 1} if filename == "tournaments.json" else {},
                "outcome": "success",
                "sha256": hashlib.sha256(body).hexdigest(),
            }
        )
    (directory / "manifest.json").write_text(
        json.dumps(
            {
                "run_id": run,
                "source": "Limitless Play",
                "api_base_url": BASE_URL,
                "game": {"id": "PTCG"},
                "collection_timestamp_utc": moment,
                "run_timestamp_utc": moment,
                "selected_tournament_ids": ["synthetic-event"],
                "requests": requests,
            }
        ),
        encoding="utf-8",
    )
    return run


def _artifacts(root: Path) -> tuple[ArtifactBatch, ArtifactBatch, ArtifactBatch]:
    raw, interim = root / "raw", root / "interim"
    older, newer = _fixture(raw, 1, newer=False), _fixture(raw, 2, newer=True)
    paths = [write_normalization(raw, interim, run) for run in (older, newer, newer)]
    return tuple(
        read_artifacts(raw, interim, run, path.name)
        for run, path in zip((older, newer, newer), paths, strict=True)
    )


def _run(
    database: MongoDatabase, older: ArtifactBatch, newer: ArtifactBatch, replay: ArtifactBatch
) -> Document:
    first_schema = initialize_schema(database)
    repeat_schema = initialize_schema(database)
    if repeat_schema["created_collections"] or repeat_schema["created_indexes"]:
        raise DatabaseCheckError("Repeated synthetic schema initialization changed definitions.")
    original_bulk = ingestion._bulk

    def interrupt(db: MongoDatabase, name: str, documents: list[Document]) -> tuple[int, int, int]:
        if name == "deck_cards":
            raise DatabaseCheckError("Synthetic failure before writing card observations.")
        return original_bulk(db, name, documents)

    try:
        with patch.object(ingestion, "_bulk", interrupt):
            ingestion.load_batch(database, newer)
    except DatabaseCheckError as error:
        if "Synthetic failure" not in str(error):
            raise
    else:
        raise DatabaseCheckError("The synthetic failure was not raised.")
    failed = database.ingestion_runs.find_one(
        {"_id": newer.batch_id}, {"status": 1, "inserted_counts": 1}
    )
    staged_count = database.standings.count_documents({})
    if (
        not failed
        or failed["status"] != "failed"
        or staged_count != 2
        or ingestion.select_observations(database)
    ):
        raise DatabaseCheckError(
            "Partial synthetic writes were published or did not match expectations."
        )
    recovered = ingestion.load_batch(database, newer)
    before = {
        name: {row["_id"]: row for row in database[name].find({})}
        for name in (*newer.counts, "tournament_observations")
    }
    exact_replay = ingestion.load_batch(database, newer)
    equivalent_replay = ingestion.load_batch(database, replay)
    after = {name: {row["_id"]: row for row in database[name].find({})} for name in before}
    if before != after or newer.batch_id != replay.batch_id:
        raise DatabaseCheckError(
            "Replay changed immutable content, identities or database timestamps."
        )
    late_older = ingestion.load_batch(database, older)
    latest = ingestion.select_observations(database)
    explicit = ingestion.select_observations(database, acquisition_id=older.acquisition_id)
    printing = database.source_card_printings.find_one()
    if (
        len(latest) != 1
        or len(explicit) != 1
        or latest[0]["acquisition_run_id"] != newer.acquisition_id
    ):
        raise DatabaseCheckError("Older observations displaced the latest verified selection.")
    if database.tournaments.find_one()["name"] != "Synthetic revised" or (
        printing["name_status"],
        printing["observation_count"],
        printing["distinct_name_count"],
    ) != ("conflicting", 3, 2):
        raise DatabaseCheckError(
            "Synthetic tournament or source-printing projection did not reconcile."
        )
    rejected = []
    for collection_name, field, value in (
        ("deck_cards", "quantity", True),
        ("source_card_printings", "collector_number", 42),
        ("tournament_observations", "observed_at", "2026-01-01T00:00:00Z"),
    ):
        collection = database[collection_name]
        invalid = collection.find_one()
        invalid.update(_id=f"synthetic-rejected-{field}", **{field: value})
        if collection_name == "deck_cards":
            invalid["ordinal"] = 1_000_000
        try:
            collection.insert_one(invalid)
        except OperationFailure as error:
            if error.code != 121:
                raise
        else:
            raise DatabaseCheckError(f"MongoDB accepted an invalid synthetic {field} field.")
        rejected.append(field)
    return {
        "database": database.name,
        "first_schema": first_schema,
        "repeat_schema": repeat_schema,
        "interrupted_batch": {
            "status": failed["status"],
            "staged_standings": staged_count,
            "visible_groups": 0,
        },
        "recovery": recovered,
        "exact_replay": exact_replay,
        "equivalent_replay": equivalent_replay,
        "late_older": late_older,
        "verified_latest_batch": ingestion.verify_batch(database, newer),
        "verified_older_batch": ingestion.verify_batch(database, older),
        "latest_observation_groups": len(latest),
        "explicit_older_groups": len(explicit),
        "mongodb_validator_rejections": rejected,
        "observed_queries": inspect_observations(database),
    }


def main() -> int:
    """Run explicit synthetic MongoDB integration on the verified local instance."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply", required=True, action="store_true", help="Allow isolated synthetic writes"
    )
    parser.parse_args()
    try:
        with TemporaryDirectory(prefix="tcg-ingestion-fixtures-") as directory:
            older, newer, replay = _artifacts(Path(directory))
            with open_business_database(Settings()) as main_database:
                target = new_synthetic_database(
                    main_database, f"tcg_intelligence_ingestion_test_{uuid4().hex[:8]}"
                )
                print(json.dumps(_run(target, older, newer, replay), sort_keys=True))
    except (DatabaseCheckError, PyMongoError, ValidationError, ValueError, OSError) as error:
        print(f"[ERROR] {safe_diagnostic(error)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
