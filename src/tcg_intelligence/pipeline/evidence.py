"""Verify profile manifests and record privacy-safe artifact references."""

import hashlib
import re
from collections import Counter
from pathlib import Path

from tcg_intelligence.adapters.limitless import RUN_ID_PATTERN, Acquisition
from tcg_intelligence.profiling import strict_json_loads
from tcg_intelligence.storage.artifact_reader import MAX_ARTIFACT_BYTES, ArtifactBatch, Document

PROFILE_CONTRACT = "limitless-local-profile/1.0"
PROFILE_FILES = frozenset(
    {
        "discovered_schemas.jsonl",
        "missingness_profiles.jsonl",
        "field_statistics.jsonl",
        "endpoint_structures.jsonl",
        "field_dictionary.jsonl",
        "candidate_keys.jsonl",
        "candidate_relationships.jsonl",
        "join_coverage.jsonl",
        "record_lineage.jsonl",
        "tournament_coverage.jsonl",
        "decklist_coverage.jsonl",
        "card_identity_profile.json",
        "source_field_conflicts.jsonl",
        "data_quality_issues.jsonl",
        "profiling_summary.json",
    }
)


def verify_file(path: Path) -> bytes:
    """Read a bounded regular artifact at its exact expected path."""
    if path.resolve() != path or not path.is_file():
        raise ValueError("A pipeline artifact is missing or redirected.")
    with path.open("rb") as stream:
        data = stream.read(MAX_ARTIFACT_BYTES + 1)
    if len(data) > MAX_ARTIFACT_BYTES:
        raise ValueError("A pipeline artifact exceeds the verification limit.")
    return data


def sha256(data: bytes) -> str:
    """Return an exact byte digest."""
    return hashlib.sha256(data).hexdigest()


def source_summary(acquisition: Acquisition) -> Document:
    """Report source digests by snapshot order without raw paths or identifiers."""
    return {
        "acquisition_id": acquisition.run_id,
        "manifest_sha256": acquisition.manifest_sha256,
        "responses": [
            {"entity": snapshot.entity, "sha256": snapshot.lineage.sha256}
            for snapshot in acquisition.snapshots
        ],
    }


def profile_summary(
    interim: Path, acquisition: Acquisition, profile_id: str, *, expected_hash: str | None = None
) -> Document:
    """Validate a named complete profile and bind it to independently verified source hashes."""
    if not re.fullmatch(RUN_ID_PATTERN, profile_id):
        raise ValueError("The profiling execution identifier is invalid.")
    directory = interim / acquisition.run_id / "profiling" / profile_id
    body = verify_file(directory / "profiling_manifest.json")
    digest = sha256(body)
    if expected_hash is not None and digest != expected_hash:
        raise ValueError("The cached profiling manifest hash changed.")
    manifest = strict_json_loads(body)
    if not isinstance(manifest, dict) or (
        manifest.get("contract_version"),
        manifest.get("profile_run_id"),
        manifest.get("acquisition_run_id"),
        manifest.get("source_manifest_sha256"),
        manifest.get("input_hashes_reverified"),
        manifest.get("complete"),
    ) != (
        PROFILE_CONTRACT,
        profile_id,
        acquisition.run_id,
        acquisition.manifest_sha256,
        True,
        True,
    ):
        raise ValueError(
            "Profiling manifest identity, version, source or completeness failed verification."
        )
    source_files = manifest.get("source_files")
    seen = {item["file"]: item["sha256"] for item in source_files}
    required = {
        snapshot.lineage.file: snapshot.lineage.sha256 for snapshot in acquisition.snapshots
    }
    if seen != required or len(source_files) != len(required):
        raise ValueError("Profiling inputs differ from verified source evidence.")
    outputs = manifest.get("outputs")
    if not isinstance(outputs, dict) or outputs.keys() != PROFILE_FILES:
        raise ValueError("Profiling artifact inventory is incompatible.")
    hashes = {}
    for filename, recorded in sorted(outputs.items()):
        content = verify_file(directory / filename)
        hashes[filename] = sha256(content)
        if hashes[filename] != recorded["sha256"]:
            raise ValueError("A profiling artifact hash does not match the manifest.")
    return {
        "acquisition_id": acquisition.run_id,
        "profile_id": profile_id,
        "manifest_sha256": digest,
        "artifact_sha256": hashes,
        "complete": True,
    }


def normalized_summary(batch: ArtifactBatch) -> Document:
    """Report immutable logical identity and physical normalization evidence."""
    return {
        "acquisition_id": batch.acquisition_id,
        "normalization_id": batch.execution_id,
        "batch_id": batch.batch_id,
        "manifest_sha256": batch.evidence["manifest_sha256"],
        "source_manifest_sha256": batch.evidence["source_manifest_sha256"],
        "artifact_sha256": batch.evidence["artifact_hashes"],
        "counts": batch.counts,
        "reference_counts": batch.references,
        "validation_issue_counts": dict(
            sorted(Counter(issue.severity for issue in batch.batch.issues).items())
        ),
        "excluded": batch.excluded,
        "observation_groups": len(batch.batch.groups),
    }
