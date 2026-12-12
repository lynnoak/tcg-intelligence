"""Offline tests for artifact verification and MongoDB publication behavior."""

import hashlib
import json
from contextlib import contextmanager, nullcontext
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError
from pymongo.errors import BulkWriteError, DuplicateKeyError, OperationFailure
from test_limitless_snapshot_reader import RUN_ID, build_archive

from tcg_intelligence.config import Settings
from tcg_intelligence.normalization.workflow import write_normalization
from tcg_intelligence.storage import business_target, ingestion
from tcg_intelligence.storage.artifact_reader import ArtifactError, read_artifacts
from tcg_intelligence.storage.collections import INDEXES, collection_schemas, initialize_schema
from tcg_intelligence.storage.mongodb import DatabaseCheckError, safe_diagnostic


@pytest.fixture
def normalized(tmp_path: Path) -> tuple[Path, Path, Path]:
    raw, interim = tmp_path / "raw", tmp_path / "interim"
    build_archive(raw)
    return raw, interim, write_normalization(raw, interim, RUN_ID)


def test_artifacts_reconcile_and_logical_identity_ignores_processing_time(
    normalized: tuple[Path, Path, Path],
) -> None:
    raw, interim, output = normalized
    replay = write_normalization(raw, interim, RUN_ID)
    first, second = [
        read_artifacts(raw, interim, RUN_ID, folder.name) for folder in (output, replay)
    ]
    assert first.batch_id == second.batch_id and first.evidence != second.evidence
    assert first.counts == {
        "tournaments": 1,
        "standings": 4,
        "decks": 2,
        "deck_cards": 1,
        "source_card_printings": 1,
    }
    assert first.excluded == 0 and first.references["tournament_groups"] == 1


@pytest.mark.parametrize(
    "defect", ["version", "unexpected_path", "record_count", "source_hash", "timestamp"]
)
def test_manifest_defects_are_rejected(normalized: tuple[Path, Path, Path], defect: str) -> None:
    raw, interim, output = normalized
    path = output / "normalization_manifest.json"
    manifest = json.loads(path.read_bytes())
    if defect == "version":
        manifest["schema_version"] = 999
    elif defect == "unexpected_path":
        manifest["outputs"]["../tournaments.jsonl"] = manifest["outputs"].pop("tournaments.jsonl")
    elif defect == "record_count":
        manifest["outputs"]["standings.jsonl"]["records"] = 999
    elif defect == "source_hash":
        manifest["source_hashes"]["games.json"] = "0" * 64
    else:
        manifest["started_at"] = "unverified"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ArtifactError):
        read_artifacts(raw, interim, RUN_ID, output.name)


def test_artifact_hash_and_model_validation(normalized: tuple[Path, Path, Path]) -> None:
    raw, interim, output = normalized
    target = output / "deck_cards.jsonl"
    card = json.loads(target.read_bytes())
    card["quantity"] = True
    body = (json.dumps(card) + "\n").encode()
    target.write_bytes(body)
    with pytest.raises(ArtifactError, match="hash or byte count"):
        read_artifacts(raw, interim, RUN_ID, output.name)
    manifest_path = output / "normalization_manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["outputs"]["deck_cards.jsonl"].update(
        sha256=hashlib.sha256(body).hexdigest(),
        bytes=len(body),
    )
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValidationError):
        read_artifacts(raw, interim, RUN_ID, output.name)


def test_run_id_path_traversal_is_rejected(normalized: tuple[Path, Path, Path]) -> None:
    raw, interim, _ = normalized
    with pytest.raises(ArtifactError, match="identifiers"):
        read_artifacts(raw, interim, RUN_ID, "../outside")


def test_schema_has_native_bson_types_and_query_indexes() -> None:
    schemas = collection_schemas()
    assert len(schemas) == 7 and set(schemas) == set(INDEXES)
    cards = schemas["deck_cards"]
    assert cards["properties"]["collector_number"]["anyOf"][0]["bsonType"] == "string"
    assert cards["properties"]["quantity"]["anyOf"][0]["bsonType"] == ["int", "long"]
    assert cards["properties"]["lineage"]["properties"]["acquired_at"] == {"bsonType": "date"}
    assert "created_at" in cards["required"] and "quantity" not in cards["required"]
    assert cards["properties"]["disposition"]["enum"] == ["accepted", "accepted_with_warnings"]
    assert not any(index.unique for index in INDEXES["standings"])


def test_schema_conflict_is_detected_before_initialization() -> None:
    database = MagicMock()
    database.list_collections.return_value = [{"name": "deck_cards", "options": {}}]
    with pytest.raises(DatabaseCheckError, match="Incompatible BSON"):
        initialize_schema(database)
    database.create_collection.assert_not_called()
    database.list_collections.return_value = [
        {
            "name": "deck_cards",
            "options": {"validator": {"$jsonSchema": collection_schemas()["deck_cards"]}},
        }
    ]
    database["deck_cards"].list_indexes.return_value = [
        {
            "name": "group_set",
            "key": {"set_code": 1, "observation_group_id": 1},
        }
    ]
    with pytest.raises(DatabaseCheckError, match="Incompatible index"):
        initialize_schema(database)
    database.create_collection.assert_not_called()


def test_immutable_bson_comparisons_ignore_processing_time_but_preserve_nulls() -> None:
    now = datetime(2026, 1, 1, microsecond=123456, tzinfo=UTC)
    expected = {
        "_id": "test",
        "placement": None,
        "created_at": now,
        "updated_at": now,
        "processing": {"processed_at": now},
        "observed_at": now,
    }
    found = ingestion._bson(expected | {"processing": {"processed_at": now + timedelta(days=1)}})
    ingestion._assert_equal(expected, found)
    assert found["observed_at"].microsecond == 123000
    del found["placement"]
    with pytest.raises(DatabaseCheckError, match="immutable content"):
        ingestion._assert_equal(expected, found)


def test_ordered_bulk_reports_matches_and_sanitized_partial_counts() -> None:
    database = MagicMock()
    result = SimpleNamespace(acknowledged=True, upserted_count=0, matched_count=1, modified_count=0)
    operation = database["standings"].bulk_write
    operation.return_value = result
    assert ingestion._bulk(database, "standings", [{"_id": "synthetic"}]) == (0, 1, 0)
    assert operation.call_args.kwargs == {"ordered": True}
    operation.side_effect = BulkWriteError(
        {
            "nUpserted": 1,
            "nMatched": 1,
            "writeErrors": [
                {"errmsg": "private source document"},
            ],
        }
    )
    with pytest.raises(ingestion._BulkFailure) as error:
        ingestion._bulk(database, "standings", [{"_id": "synthetic"}])
    assert error.value.counts == (1, 1, 0)
    assert "private" not in safe_diagnostic(error.value)


def test_loader_lock_rejects_concurrency_and_only_removes_its_own_lock() -> None:
    database = MagicMock()
    with ingestion._loader_lock(database):
        pass
    lock = database.ingestion_runs.insert_one.call_args.args[0]
    database.ingestion_runs.delete_one.assert_called_once_with(
        {"_id": "loader-lock", "owner": lock["owner"]}
    )
    database.ingestion_runs.delete_one.reset_mock()
    database.ingestion_runs.insert_one.side_effect = DuplicateKeyError("Synthetic conflict")
    with pytest.raises(DatabaseCheckError, match="loader lock"), ingestion._loader_lock(database):
        pytest.fail("A concurrent loader entered")
    database.ingestion_runs.delete_one.assert_not_called()


def test_quarantine_prevents_writes(tmp_path: Path) -> None:
    raw, interim = tmp_path / "raw", tmp_path / "interim"
    build_archive(raw, standings=[{"decklist": 7}])
    path = write_normalization(raw, interim, RUN_ID)
    batch = read_artifacts(raw, interim, RUN_ID, path.name)
    database = MagicMock()
    assert batch.excluded == 1
    with pytest.raises(DatabaseCheckError, match="Quarantine"):
        ingestion.load_batch(database, batch)
    assert not database.mock_calls


def test_failed_batch_never_publishes_and_retry_passes_readback(
    normalized: tuple[Path, Path, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, interim, output = normalized
    artifact = read_artifacts(raw, interim, RUN_ID, output.name)
    database = MagicMock()
    database.with_options.return_value = database
    database.ingestion_runs.find_one.return_value = None
    monkeypatch.setattr(ingestion, "inspect_schema", lambda *_: None)
    monkeypatch.setattr(ingestion, "_loader_lock", lambda *_: nullcontext())
    monkeypatch.setattr(ingestion, "_preflight", lambda *_: None)
    bulk = MagicMock(side_effect=OperationFailure("Private upstream detail"))
    monkeypatch.setattr(ingestion, "_bulk", bulk)
    with pytest.raises(OperationFailure):
        ingestion.load_batch(database, artifact)
    failure = database.ingestion_runs.update_one.call_args.args[1]["$set"]
    assert failure["status"] == "failed" and "Private" not in failure["last_error"]
    database.tournament_observations.update_many.assert_not_called()
    bulk.side_effect = None
    bulk.return_value = (1, 0, 0)
    database.ingestion_runs.find_one.return_value = {"status": "failed"}
    verified = {**artifact.counts, "tournament_observations": 1}
    proof = MagicMock(return_value={"verified_counts": verified})
    monkeypatch.setattr(ingestion, "verify_batch", proof)
    monkeypatch.setattr(ingestion, "_project", lambda *_: {})
    assert ingestion.load_batch(database, artifact)["status"] == "succeeded"
    proof.assert_called_once_with(database, artifact, require_published=False)
    states = [
        call.args[1].get("$set", {}).get("status")
        for call in database.ingestion_runs.update_one.call_args_list
    ]
    assert [state for state in states if state] == [
        "loading",
        "failed",
        "loading",
        "validating",
        "succeeded",
    ]


def test_selection_filters_failed_batches_and_rejects_ties() -> None:
    database = MagicMock()
    database.ingestion_runs.find.return_value = [{"_id": "published"}]
    now = datetime(2026, 1, 2, tzinfo=UTC)
    latest = {"_id": "new", "tournament_id": "t", "observed_at": now}
    older = {"_id": "old", "tournament_id": "t", "observed_at": now - timedelta(days=1)}
    database.tournament_observations.find.return_value.sort.return_value = [latest, older]
    assert ingestion.select_observations(database) == [latest]
    query = database.tournament_observations.find.call_args.args[0]
    assert query["ingestion_batch_id"] == {"$in": ["published"]}
    assert query["verification_status"] == "verified"
    database.tournament_observations.find.return_value.sort.return_value = [
        latest,
        latest | {"_id": "tie"},
    ]
    with pytest.raises(DatabaseCheckError, match="ordering timestamp"):
        ingestion.select_observations(database)


def test_read_back_rejects_unpublished_or_wrong_identifier_sets(
    normalized: tuple[Path, Path, Path],
) -> None:
    raw, interim, output = normalized
    batch = read_artifacts(raw, interim, RUN_ID, output.name)
    database = MagicMock()
    database.ingestion_runs.find_one.return_value = {"status": "failed"}
    with pytest.raises(DatabaseCheckError, match="not published"):
        ingestion.verify_batch(database, batch)
    database.ingestion_runs.find_one.return_value = {"status": "succeeded"}
    with pytest.raises(DatabaseCheckError, match="identifier sets"):
        ingestion.verify_batch(database, batch)


def test_business_target_requires_infrastructure_ownership(monkeypatch: pytest.MonkeyPatch) -> None:
    database = MagicMock()

    @contextmanager
    def verified(*_args):
        yield database

    monkeypatch.setattr(business_target, "open_verified_local_database", verified)
    monkeypatch.setattr(business_target, "initialization_status", lambda *_: "not initialized")
    with (
        pytest.raises(DatabaseCheckError, match="ownership metadata"),
        business_target.open_business_database(Settings(_env_file=None)),
    ):
        pytest.fail("Unowned target was accepted")
    database.name = "tcg_intelligence"
    with pytest.raises(DatabaseCheckError, match="approved local namespace"):
        business_target.new_synthetic_database(database, "another_project")
