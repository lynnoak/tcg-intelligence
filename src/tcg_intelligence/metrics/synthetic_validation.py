"""Exercise fixed calculations on a project-owned synthetic MongoDB cohort."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from tcg_intelligence.adapters.limitless import BASE_URL, PROVIDER
from tcg_intelligence.config import Settings
from tcg_intelligence.models.common import identity
from tcg_intelligence.normalization.workflow import write_normalization
from tcg_intelligence.storage import ingestion
from tcg_intelligence.storage.artifact_reader import Document, read_artifacts
from tcg_intelligence.storage.business_target import new_synthetic_database, open_business_database
from tcg_intelligence.storage.collections import initialize_schema
from tcg_intelligence.storage.mongodb import DatabaseCheckError, MongoDatabase

from .examples import EXPECTED, ROWS, example_result
from .requirements import MODELS


def write_metric_fixture(root: Path, day: int) -> str:
    """Write one deterministic acquisition from the synthetic metric fixture."""
    moment = f"2026-01-{day:02d}T00:00:00Z"
    run = f"202601{day:02d}T000000Z-abcd1234"
    states = {}
    files = {"/games": ("games.json", [{"id": "PTCG"}])}
    details = []
    for mode in ("online", "in-person"):
        detail = {
            "id": f"synthetic-{mode}",
            "game": "PTCG",
            "name": f"Synthetic {mode}",
            "format": "STANDARD",
            "date": moment,
            "players": 2 if day == 2 or mode == "in-person" else 1,
            "isOnline": mode == "online",
        }
        details.append(detail)
        if mode == "online" and day == 2:
            standings = [
                {
                    "placing": place,
                    "decklist": {
                        "pokemon": [
                            {
                                "set": set_code,
                                "number": number,
                                "name": "Shared label" if set_code == "TEST" else "Other label",
                                "count": quantity,
                            }
                            for deck_id, set_code, number, quantity in ROWS
                            if deck_id == deck
                        ],
                        "trainer": [],
                        "energy": [],
                    },
                }
                for deck, place in (("deck-a", 1), ("deck-b", None))
            ]
        else:
            standings = [{"placing": None} for _ in range(detail["players"])]
        key = detail["id"]
        files[f"/tournaments/{key}/details"] = (f"tournament_details/{key}.json", detail)
        files[f"/tournaments/{key}/standings"] = (f"standings/{key}.json", standings)
    files["/tournaments"] = ("tournaments.json", details)
    for route, (name, payload) in files.items():
        path = root / run / name
        path.parent.mkdir(parents=True, exist_ok=True)
        encoded = json.dumps(payload).encode()
        path.write_bytes(encoded)
        params = {"game": "PTCG", "limit": 2} if route == "/tournaments" else {}
        suffix = "?game=PTCG&limit=2" if params else ""
        states[name] = {
            "url": BASE_URL + route + suffix,
            "file": name,
            "status": 200,
            "utc": moment,
            "params": params,
            "outcome": "success",
            "sha256": hashlib.sha256(encoded).hexdigest(),
        }
    (root / run / "manifest.json").write_text(
        json.dumps(
            {
                "run_id": run,
                "source": "Limitless Play",
                "api_base_url": BASE_URL,
                "game": {"id": "PTCG"},
                "collection_timestamp_utc": moment,
                "run_timestamp_utc": moment,
                "selected_tournament_ids": [detail["id"] for detail in details],
                "requests": list(states.values()),
            }
        ),
        encoding="utf-8",
    )
    return run


def _aggregate(database: MongoDatabase, groups: list[Document]) -> tuple[dict, dict, dict]:
    ids = [row["_id"] for row in groups]
    group_filter = {"observation_group_id": {"$in": ids}}
    events = list(
        database.tournament_observations.aggregate(
            [
                {"$match": {"_id": {"$in": ids}}},
                {
                    "$group": {
                        "_id": "$tournament.event_mode",
                        "groups": {"$addToSet": "$_id"},
                        "count": {"$sum": 1},
                        "reported": {"$sum": "$tournament.reported_participant_count"},
                        "valid_reported": {
                            "$sum": {
                                "$cond": [
                                    {"$isNumber": "$tournament.reported_participant_count"},
                                    1,
                                    0,
                                ]
                            }
                        },
                    }
                },
            ]
        )
    )
    available, standing_count = 0, 0
    by_mode = {}
    for event in events:
        subgroup = {"observation_group_id": {"$in": event["groups"]}}
        counts = list(
            database.standings.aggregate(
                [
                    {"$match": subgroup},
                    {
                        "$group": {
                            "_id": None,
                            "standing_count": {"$sum": 1},
                            "available": {
                                "$sum": {"$cond": [{"$eq": ["$decklist_state", "present"]}, 1, 0]}
                            },
                        }
                    },
                ]
            )
        )
        actual = {key: counts[0][key] if counts else 0 for key in ("available", "standing_count")}
        by_mode[event["_id"]] = actual
        available += actual["available"]
        standing_count += actual["standing_count"]
    decks = list(
        database.decks.find(
            {
                **group_filter,
                "structural_status": "valid",
                "quantity_completeness": "complete",
            },
            {"_id": 1},
        )
    )
    card_filter = {
        **group_filter,
        "deck_id": {"$in": [row["_id"] for row in decks]},
        "quantity": {"$gt": 0},
    }
    per_deck_set = list(
        database.deck_cards.aggregate(
            [
                {"$match": card_filter},
                {"$group": {"_id": "$deck_id", "sets": {"$addToSet": "$set_code"}}},
            ]
        )
    )
    assessable = {row["_id"] for row in per_deck_set if all(row["sets"])}
    printing_id = identity("source-printing", PROVIDER, "PTCG", "TEST", "001")
    actual_cards = list(
        database.deck_cards.aggregate(
            [
                {"$match": card_filter},
                {
                    "$facet": {
                        "printing": [
                            {"$match": {"source_printing_id": printing_id}},
                            {
                                "$group": {
                                    "_id": None,
                                    "decks": {"$addToSet": "$deck_id"},
                                    "copies": {"$sum": "$quantity"},
                                }
                            },
                        ],
                        "set": [
                            {"$match": {"set_code": {"$type": "string", "$ne": ""}}},
                            {"$group": {"_id": "$set_code", "copies": {"$sum": "$quantity"}}},
                        ],
                    }
                },
            ]
        )
    )
    cards = actual_cards[0]
    matching = cards["printing"][0] if cards["printing"] else {"copies": 0, "decks": []}
    sets = {row["_id"]: row["copies"] for row in cards["set"]}
    metrics = {
        "B1-001": (sum(row["count"] for row in events), None),
        "B1-002": (sum(row["reported"] for row in events), None),
        "C8-001": (available, standing_count),
        "C1-001": (len(matching["decks"]), len(decks)),
        "C1-002": (matching["copies"], None),
        "C2-001": (sets.get("TEST", 0), sum(sets.values())),
        "C2-002": (
            sum(row["_id"] in assessable and "TEST" in row["sets"] for row in per_deck_set),
            len(assessable),
        ),
    }
    coverage = {
        "selected_groups": len(ids),
        "standings": standing_count,
        "eligible_decks": len(decks),
        "valid_reported_counts": sum(row["valid_reported"] for row in events),
    }
    return metrics, coverage, by_mode


def _main_state(database: MongoDatabase) -> dict:
    names = sorted(database.list_collection_names())
    return {
        "collections": names,
        "counts": {name: database[name].count_documents({}) for name in names},
    }


def validate_selected_examples(target: MongoDatabase, groups: list[Document]) -> dict:
    """Check all seven fixed examples on the selected published synthetic cohort."""
    actual, coverage, modes = _aggregate(target, groups)
    empty, empty_coverage, _ = _aggregate(target, [])
    ip_zero, ip_coverage, _ = _aggregate(
        target,
        [group for group in groups if group["tournament"]["event_mode"] == "in_person"],
    )
    by_mode_expected = {
        "online": {"available": 2, "standing_count": 2},
        "in_person": {"available": 0, "standing_count": 2},
    }
    if actual != EXPECTED or modes != by_mode_expected:
        raise ValueError("Synthetic calculations or mode coverage disagree.")
    evidence = f"{target.name}: synthetic published groups"
    warnings = [
        "Observed synthetic events have unknown completion; in-person decks are unavailable."
    ]
    results = {
        key: example_result(
            key,
            parts,
            coverage=coverage,
            evidence=evidence,
            warnings=warnings,
            missing=key == "B1-002" and not coverage["valid_reported_counts"],
        )
        for key, parts in actual.items()
    }
    empty_result = example_result(
        "C1-001",
        empty["C1-001"],
        coverage=empty_coverage,
        evidence=evidence,
        warnings=warnings,
    )
    zero_result = example_result(
        "C1-001",
        ip_zero["C1-001"],
        coverage=ip_coverage,
        evidence=evidence,
        warnings=warnings,
    )
    valid_zero = example_result(
        "C8-001",
        ip_zero["C8-001"],
        coverage=ip_coverage,
        evidence=evidence,
        warnings=warnings,
    )
    if (empty_result.status, zero_result.status, valid_zero.value) != (
        "empty_cohort",
        "zero_denominator",
        0.0,
    ):
        raise ValueError("Synthetic missing-value and zero-denominator checks failed.")
    return {
        "coverage_by_mode": modes,
        "actual": actual,
        "results": {key: result.model_dump() for key, result in results.items()},
        "edge_cases": {
            "empty": empty_result.model_dump(),
            "zero_denominator": zero_result.model_dump(),
            "valid_zero": valid_zero.model_dump(),
        },
    }


def validate_mongodb() -> dict:
    """Run isolated integration with published history and a failed newer batch."""
    with TemporaryDirectory(prefix="tcg-metric-fixtures-") as directory:
        root = Path(directory)
        archives, interim = root / "raw", root / "interim"
        with open_business_database(Settings()) as main:
            before = _main_state(main)
            target = new_synthetic_database(
                main, f"tcg_intelligence_ingestion_test_{uuid4().hex[:8]}"
            )
            initialize_schema(target)
            batches = []
            for day in (1, 2, 3):
                run = write_metric_fixture(archives, day)
                path = write_normalization(archives, interim, run)
                batches.append(read_artifacts(archives, interim, run, path.name))
            ingestion.load_batch(target, batches[0])
            ingestion.load_batch(target, batches[1])
            with patch.object(
                ingestion, "verify_batch", side_effect=DatabaseCheckError("Synthetic gate check.")
            ):
                try:
                    ingestion.load_batch(target, batches[2])
                except DatabaseCheckError as error:
                    if str(error) != "Synthetic gate check.":
                        raise
                else:
                    raise ValueError("The synthetic publication interruption did not occur.")
            groups = ingestion.select_observations(target)
            historical = ingestion.select_observations(
                target, acquisition_id=batches[0].acquisition_id
            )
            failed = ingestion.select_observations(target, acquisition_id=batches[2].acquisition_id)
            if (
                len(groups) != 2
                or len(historical) != 2
                or failed
                or any(group["completion_status"] != "unknown" for group in groups)
                or any(group["acquisition_run_id"] != batches[1].acquisition_id for group in groups)
                or target.tournament_observations.count_documents({}) != 6
                or target.ingestion_runs.count_documents({"status": "failed"}) != 1
            ):
                raise ValueError(
                    "Observation selection failed synthetic publication or finality checks."
                )
            examples = validate_selected_examples(target, groups)
            if before != _main_state(main):
                raise ValueError("Main database counts changed during synthetic validation.")
            return {
                "database": target.name,
                "physical_groups": 6,
                "published_groups": 4,
                "selected_groups": 2,
                "historical_groups": 2,
                "failed_groups_selected": 0,
                "verified_completed_groups": 0,
                "synthetic_documents": {name: target[name].count_documents({}) for name in MODELS},
                "main_unchanged": True,
                "main_counts": before["counts"],
                **examples,
            }
