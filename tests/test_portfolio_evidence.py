"""Offline integrity and privacy checks for the minimized portfolio format."""

import json
from hashlib import sha256
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from tcg_intelligence.pipeline.portfolio_validation import generate_fixture
from tcg_intelligence.storage.artifact_reader import ArtifactError
from tcg_intelligence.storage.ingestion import select_observations
from tcg_intelligence.storage.portfolio_evidence import PAYLOAD, read_portfolio


@pytest.fixture
def evidence(tmp_path: Path) -> Path:
    directory = tmp_path / "minimized"
    generate_fixture(directory)
    return directory


def test_minimized_archive_matches_reference_counts_and_replay(
    evidence: Path, tmp_path: Path
) -> None:
    manifest, artifact = read_portfolio(evidence)
    assert artifact.counts == {
        "tournaments": 2,
        "standings": 65,
        "decks": 2,
        "deck_cards": 5,
        "source_card_printings": 3,
    }
    assert len(manifest.requests) == 6 and all(item.status == 200 for item in manifest.requests)
    assert artifact.excluded == 0
    assert {row.completion_status for row in artifact.batch.tournaments} == {"unknown"}
    assert all(standing.placement is None for standing in artifact.batch.standings)
    assert (
        sum(row["excluded_standings"] for row in artifact.batch.portfolio_coverage.values()) == 10
    )
    assert (
        sum(row["available_top64_decklists"] for row in artifact.batch.portfolio_coverage.values())
        == 3
    )
    assert {file.name for file in evidence.iterdir()} == {PAYLOAD, "manifest.json"}
    content = (evidence / PAYLOAD).read_bytes()
    assert (
        b"private-fixture" not in content
        and b"OUTSIDE" not in content
        and b'"placing"' not in content
    )
    other = tmp_path / "same-evidence"
    generate_fixture(other)
    assert read_portfolio(other)[1].batch_id == artifact.batch_id


@pytest.mark.parametrize(
    "defect", ["missing", "version", "hash", "ledger", "incomplete", "bad_policy"]
)
def test_manifest_and_hash_fail_closed(evidence: Path, defect: str) -> None:
    path = evidence / "manifest.json"
    manifest = json.loads(path.read_bytes())
    match = None
    if defect == "missing":
        path.unlink()
    elif defect == "hash":
        (evidence / PAYLOAD).write_bytes(b"{}")
        match = "hash"
    else:
        if defect == "version":
            manifest.pop("schema_version")
            match = "fields"
        elif defect == "bad_policy":
            manifest["selection_policy"] = "all"
        elif defect == "ledger":
            manifest["requests"][0]["response_sha256"] = "0" * 64
            match = "ledger"
        else:
            manifest["observation_complete"] = False
            manifest["discovery_complete"] = False
            match = "incomplete"
        path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises((ArtifactError, ValidationError), match=match):
        read_portfolio(evidence)


@pytest.mark.parametrize(
    "defect", ["personal", "cap", "out_of_cohort_offset", "invalid_with_cards"]
)
def test_payload_shape_and_privacy_are_validated_even_with_matching_hash(
    evidence: Path, defect: str
) -> None:
    path = evidence / PAYLOAD
    contents = json.loads(path.read_bytes())
    large = max(contents["events"], key=lambda event: event["observed_standings"])
    row = large["standings"][0]
    if defect == "personal":
        row["player"] = "private-fixture"
    elif defect == "cap":
        large["standings"].extend([row, row])
    elif defect == "out_of_cohort_offset":
        row["source_offset"] = 100
    else:
        row["deck_state"] = "invalid"
    encoded = json.dumps(contents).encode()
    path.write_bytes(encoded)
    metadata_path = evidence / "manifest.json"
    manifest = json.loads(metadata_path.read_bytes())
    manifest.update(payload_bytes=len(encoded), payload_sha256=sha256(encoded).hexdigest())
    metadata_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValidationError):
        read_portfolio(evidence)


def test_published_selection_partitions_full_and_portfolio_batches() -> None:
    database = MagicMock()
    database.ingestion_runs.find.return_value = [
        {"_id": "ingestion:v1:full"},
        {"_id": "portfolio-ingestion:v1:bounded"},
    ]
    select_observations(database)
    assert database.tournament_observations.find.call_args.args[0]["ingestion_batch_id"] == {
        "$in": ["ingestion:v1:full"]
    }
    select_observations(database, portfolio=True, acquisition_id="named")
    query = database.tournament_observations.find.call_args.args[0]
    assert query["ingestion_batch_id"] == {"$in": ["portfolio-ingestion:v1:bounded"]}
    assert query["acquisition_run_id"] == "named"
    assert database.ingestion_runs.find.call_args.args[0] == {"status": "succeeded"}
