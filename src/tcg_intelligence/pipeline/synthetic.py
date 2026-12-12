"""Safe target selection and publication checks for the fixed synthetic pipeline."""

import re
from unittest.mock import patch

from tcg_intelligence.storage import ingestion
from tcg_intelligence.storage.artifact_reader import ArtifactBatch, Document
from tcg_intelligence.storage.business_target import new_synthetic_database
from tcg_intelligence.storage.collections import OPERATIONAL_COLLECTIONS
from tcg_intelligence.storage.mongodb import DatabaseCheckError, MongoDatabase

TARGET_PATTERN = r"tcg_intelligence_ingestion_test_[0-9a-f]{8}"
EXPECTED_COUNTS = (
    {"tournaments": 2, "standings": 3, "decks": 0, "deck_cards": 0, "source_card_printings": 0},
    {"tournaments": 2, "standings": 4, "decks": 2, "deck_cards": 5, "source_card_printings": 3},
    {"tournaments": 2, "standings": 3, "decks": 0, "deck_cards": 0, "source_card_printings": 0},
)
INTERRUPTED = "Synthetic interruption before publication."


def main_counts(database: MongoDatabase) -> dict[str, int]:
    """Record the main database collection inventory and aggregate counts."""
    return {
        name: database[name].count_documents({})
        for name in sorted(database.list_collection_names())
    }


def synthetic_target(
    main: MongoDatabase, name: str, workspace_id: str, *, reuse: bool
) -> MongoDatabase:
    """Open a fresh or explicitly bound pipeline target on the guarded server."""
    if main.name != "tcg_intelligence" or not re.fullmatch(TARGET_PATTERN, name):
        raise DatabaseCheckError("The pipeline target is outside the synthetic namespace.")
    target = main.client[name]
    existing = set(target.list_collection_names())
    expected_marker = {
        "_id": "test-owner",
        "project_name": "tcg-intelligence",
        "purpose": "synthetic-ingestion-validation",
        "pipeline_workspace_id": workspace_id,
    }
    if existing:
        if (
            not reuse
            or existing - {"project_metadata", *EXPECTED_COUNTS[0], *OPERATIONAL_COLLECTIONS}
            or target.project_metadata.find_one({"_id": "test-owner"}) != expected_marker
        ):
            raise DatabaseCheckError(
                "The synthetic target belongs to a different or unverified execution."
            )
    else:
        target = new_synthetic_database(main, name)
        result = target.project_metadata.update_one(
            {"_id": "test-owner"}, {"$set": {"pipeline_workspace_id": workspace_id}}
        )
        if result.modified_count != 1:
            raise DatabaseCheckError("The synthetic workspace binding was not acknowledged.")
    return target


def ingest_examples(
    database: MongoDatabase, batches: list[ArtifactBatch], *, interrupt: bool
) -> Document:
    """Exercise loader recovery and leave the third acquisition intentionally unpublished."""
    if len(batches) != 3 or any(
        batch.counts != expected or batch.excluded
        for batch, expected in zip(batches, EXPECTED_COUNTS, strict=True)
    ):
        raise ValueError("Synthetic normalized counts differ from the fixture contract.")
    written = [ingestion.load_batch(database, batches[0])]
    if not interrupt:
        written.append(ingestion.load_batch(database, batches[1]))
    withheld = batches[1 if interrupt else 2]
    with patch.object(ingestion, "verify_batch", side_effect=DatabaseCheckError(INTERRUPTED)):
        try:
            ingestion.load_batch(database, withheld)
        except DatabaseCheckError as error:
            if str(error) != INTERRUPTED:
                raise
        else:
            raise DatabaseCheckError("The synthetic publication interruption did not execute.")
    run = database.ingestion_runs.find_one({"_id": withheld.batch_id})
    if (
        run is None
        or run["status"] != "failed"
        or ingestion.select_observations(database, acquisition_id=withheld.acquisition_id)
    ):
        raise DatabaseCheckError("The interrupted synthetic batch was not safely withheld.")
    return {
        "published_writes": [item["write_results"] for item in written],
        "withheld": {
            "batch_id": withheld.batch_id,
            "status": run["status"],
            "visible_groups": 0,
            "inserted_counts": run["inserted_counts"],
        },
        "logical_batches": [batch.batch_id for batch in batches],
    }


def cohort_examples(
    database: MongoDatabase,
    batches: list[ArtifactBatch],
) -> tuple[list[Document], Document]:
    """Select and reconcile only published groups and verify explicit history."""
    latest = ingestion.select_observations(database)
    historical = ingestion.select_observations(database, acquisition_id=batches[0].acquisition_id)
    failed = ingestion.select_observations(database, acquisition_id=batches[2].acquisition_id)
    physical = database.tournament_observations.count_documents({})
    if (
        len(latest) != 2
        or len(historical) != 2
        or failed
        or physical != 6
        or any(group["acquisition_run_id"] != batches[1].acquisition_id for group in latest)
        or any(group["completion_status"] != "unknown" for group in latest)
    ):
        raise DatabaseCheckError("Published synthetic cohort or historical selection disagrees.")
    return latest, {
        "physical_groups": physical,
        "published_groups": len(latest) + len(historical),
        "selected_groups": len(latest),
        "historical_groups": len(historical),
        "withheld_groups_selected": len(failed),
        "verified_completed_groups": 0,
    }
