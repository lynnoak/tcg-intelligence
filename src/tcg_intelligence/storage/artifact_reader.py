"""Verify normalized JSONL and its acquisition evidence before database access."""

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from tcg_intelligence.adapters.limitless import RUN_ID_PATTERN, load_acquisition
from tcg_intelligence.models import Deck, DeckCard, SourceCardPrinting, Standing, Tournament
from tcg_intelligence.models.common import (
    NORMALIZATION_VERSION,
    SCHEMA_VERSION,
    Entity,
    TournamentObservation,
    ValidationIssue,
    identity,
)
from tcg_intelligence.normalization.limitless import NormalizedBatch, normalize_acquisition
from tcg_intelligence.normalization.workflow import validate_references
from tcg_intelligence.profiling import strict_json_loads

ENTITY_MODELS = {
    "tournaments": Tournament,
    "standings": Standing,
    "decks": Deck,
    "deck_cards": DeckCard,
    "source_card_printings": SourceCardPrinting,
}
STORAGE_VERSION = 1
MAX_ARTIFACT_BYTES = 128 * 1024 * 1024
type Document = dict[str, Any]


class ArtifactError(ValueError):
    """A normalized artifact failed a safe, offline validation check."""


def _read(directory: Path, name: str) -> bytes:
    path = directory / name
    if path.resolve() != path or not path.is_file():
        raise ArtifactError(
            "A required artifact is missing or resolves outside its declared location."
        )
    with path.open("rb") as stream:
        body = stream.read(MAX_ARTIFACT_BYTES + 1)
    if len(body) > MAX_ARTIFACT_BYTES:
        raise ArtifactError("An artifact exceeded the reader byte limit.")
    return body


def _stable(record: Entity) -> bytes:
    data = record.json_record()
    data["processing"].pop("processed_at")
    return (
        json.dumps(
            data, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False
        ).encode("ascii")
        + b"\n"
    )


@dataclass(frozen=True, slots=True)
class ArtifactBatch:
    acquisition_id: str
    execution_id: str
    provider: str
    batch_id: str
    batch: NormalizedBatch
    evidence: Document
    references: dict[str, int]

    @property
    def counts(self) -> dict[str, int]:
        """Return storage-eligible counts separately from the input summary."""
        return {
            name: sum(item.storage_eligible for item in rows)
            for name, rows in self.batch.collections().items()
        }

    @property
    def excluded(self) -> int:
        """Return the number of records that require quarantine or rejection."""
        return sum(
            not item.storage_eligible for rows in self.batch.collections().values() for item in rows
        )


def read_artifacts(
    raw_root: Path, interim_root: Path, run_id: str, execution_id: str
) -> ArtifactBatch:
    """Validate all named artifacts, raw evidence and reproducible business content."""
    if not all(re.fullmatch(RUN_ID_PATTERN, value) for value in (run_id, execution_id)):
        raise ArtifactError(
            "Acquisition and normalization IDs must be archived execution identifiers."
        )
    directory = interim_root.resolve() / run_id / "normalized" / execution_id
    if directory.resolve() != directory:
        raise ArtifactError("Normalization directory must be free of redirected paths.")
    body = _read(directory, "normalization_manifest.json")
    manifest = strict_json_loads(body)
    if (
        not isinstance(manifest, dict)
        or (
            manifest.get("status"),
            manifest.get("acquisition_run_id"),
            manifest.get("execution_id"),
            manifest.get("normalization_version"),
        )
        != ("complete", run_id, execution_id, NORMALIZATION_VERSION)
        or (
            type(manifest.get("schema_version")) is not int
            or manifest["schema_version"] != SCHEMA_VERSION
            or manifest.get("input_hashes_reverified") is not True
        )
    ):
        raise ArtifactError("Unsupported or incomplete normalization manifest.")
    try:
        started = datetime.fromisoformat(manifest["started_at"])
        finished = datetime.fromisoformat(manifest["finished_at"])
    except (KeyError, TypeError, ValueError):
        raise ArtifactError("Normalization execution timestamps are invalid.") from None
    if (
        started.utcoffset() != timedelta(0)
        or finished.utcoffset() != timedelta(0)
        or finished < started
    ):
        raise ArtifactError("Normalization execution times must be ordered UTC timestamps.")
    artifact_names = {f"{name}.jsonl" for name in ENTITY_MODELS} | {
        "validation_issues.jsonl",
        "normalization_summary.json",
    }
    files = manifest.get("outputs")
    if not isinstance(files, dict) or files.keys() != artifact_names:
        raise ArtifactError("Normalization manifest contains missing or unexpected artifact paths.")
    acquisition = load_acquisition(raw_root, run_id)
    if manifest.get("source_manifest_sha256") != acquisition.manifest_sha256 or (
        manifest.get("source_hashes")
        != {item.lineage.file: item.lineage.sha256 for item in acquisition.snapshots}
    ):
        raise ArtifactError("Normalized source references do not match the verified acquisition.")
    payloads = {name: _read(directory, name) for name in sorted(artifact_names)}
    for name, payload in payloads.items():
        metadata = files[name]
        if (
            not isinstance(metadata, dict)
            or hashlib.sha256(payload).hexdigest() != metadata.get("sha256")
            or (type(metadata.get("bytes")) is not int or len(payload) != metadata["bytes"])
        ):
            raise ArtifactError(f"Artifact hash or byte count failed for {name}.")
    groups = manifest.get("groups")
    if not isinstance(groups, list):
        raise ArtifactError("Normalization manifest has no observation-group inventory.")
    batch = NormalizedBatch(
        groups=[
            TournamentObservation.model_validate_json(json.dumps(group, allow_nan=False))
            for group in groups
        ]
    )
    summary = strict_json_loads(payloads["normalization_summary.json"])
    if not isinstance(summary, dict) or summary != manifest.get("summary"):
        raise ArtifactError("The normalization summary does not match the manifest.")
    stable_hashes = {}
    for name, model in ENTITY_MODELS.items():
        filename = f"{name}.jsonl"
        records = [model.model_validate_json(line) for line in payloads[filename].splitlines()]
        if type(files[filename].get("records")) is not int or files[filename]["records"] != len(
            records
        ):
            raise ArtifactError(f"Recorded and actual JSONL counts differ for {name}.")
        proof = hashlib.sha256()
        for record in records:
            proof.update(_stable(record))
        stable_hashes[name] = proof.hexdigest()
        if stable_hashes[name] != files[filename].get("stable_content_sha256"):
            raise ArtifactError(f"Stable business-content hash failed for {name}.")
        setattr(batch, name, records)
    batch.issues = [
        ValidationIssue.model_validate_json(line)
        for line in payloads["validation_issues.jsonl"].splitlines()
    ]
    if (
        files["validation_issues.jsonl"].get("records") != len(batch.issues)
        or any(issue.severity == "critical" for issue in batch.issues)
        or summary.get("entity_counts")
        != {name: len(rows) for name, rows in batch.collections().items()}
        or summary.get("issues_by_severity")
        != dict(Counter(issue.severity for issue in batch.issues))
    ):
        raise ArtifactError("Normalization accounting and validation status did not reconcile.")
    dispositions = Counter(
        item.disposition for rows in batch.collections().values() for item in rows
    )
    if (
        summary.get("disposition_totals")
        != {
            state: dispositions[state]
            for state in ("accepted", "accepted_with_warnings", "quarantined", "rejected")
        }
        or summary.get("total_business_entities") != dispositions.total()
    ):
        raise ArtifactError("Recorded disposition and entity totals differ from the models.")
    # Independent replay verifies source-derived identifiers, references, models and dispositions.
    replay = (
        normalize_acquisition(acquisition, batch.tournaments[0].processing.processed_at)
        if batch.tournaments
        else None
    )
    if replay is None or replay.groups != batch.groups or replay.issues != batch.issues:
        raise ArtifactError(
            "Normalized observation groups or issues differ from verified source evidence."
        )
    for name, records in replay.collections().items():
        if hashlib.sha256(b"".join(map(_stable, records))).hexdigest() != stable_hashes[name]:
            raise ArtifactError(f"Normalized {name} differs from verified source evidence.")
    batch.extracted_counts = replay.extracted_counts
    references = validate_references(batch)
    provider = batch.tournaments[0].provider
    batch_id = identity(
        "ingestion",
        provider,
        run_id,
        NORMALIZATION_VERSION,
        SCHEMA_VERSION,
        STORAGE_VERSION,
        *(stable_hashes[name] for name in ENTITY_MODELS),
    )
    return ArtifactBatch(
        run_id,
        execution_id,
        provider,
        batch_id,
        batch,
        {
            "normalization_execution_id": execution_id,
            "manifest_sha256": hashlib.sha256(body).hexdigest(),
            "source_manifest_sha256": acquisition.manifest_sha256,
            "artifact_hashes": {name: files[name]["sha256"] for name in sorted(files)},
            "started_at": manifest["started_at"],
        },
        references,
    )
