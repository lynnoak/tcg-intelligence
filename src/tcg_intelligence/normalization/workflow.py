"""Verify, normalize and publish versioned local evidence artifacts."""

import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from tcg_intelligence.adapters.limitless import Acquisition, load_acquisition
from tcg_intelligence.models.common import (
    NORMALIZATION_VERSION,
    SCHEMA_VERSION,
    SourceEvidence,
    ValidationIssue,
)
from tcg_intelligence.profiling import json_pointer

from .limitless import NormalizationFailure, NormalizedBatch, normalize_acquisition


def _scope(evidence: SourceEvidence) -> tuple[str, str, str]:
    return evidence.provider, evidence.game, evidence.acquisition_run_id


def _snapshot(evidence: SourceEvidence) -> tuple[str, str, str]:
    return evidence.snapshot_path, evidence.sha256, evidence.endpoint


def validate_references(batch: NormalizedBatch) -> dict[str, int]:
    """Verify normalized identity uniqueness and coherent source/reference scopes."""
    for collection, source in (
        ("tournaments", "details"),
        ("standings", "standings"),
        ("decks", "decklists"),
        ("deck_cards", "cards"),
    ):
        if len(getattr(batch, collection)) != batch.extracted_counts.get(source):
            raise NormalizationFailure("Extracted and normalized observation counts differ.", [])
    for entities in batch.collections().values():
        if len(entities) != len({item.id for item in entities}):
            raise NormalizationFailure("Duplicate normalized identifiers were found.", [])
        if any((item.provider, item.game) != _scope(item.lineage)[:2] for item in entities):
            raise NormalizationFailure("An entity namespace differs from its source evidence.", [])
    groups = {item.id: item for item in batch.groups}
    if len(groups) != len(batch.groups) or len(groups) != len(batch.tournaments):
        raise NormalizationFailure("Tournament observation groups are not unique and complete.", [])
    tournaments = {item.id: item for item in batch.tournaments}
    standings = {item.id: item for item in batch.standings}
    standing_counts = Counter(item.tournament_id for item in batch.standings)
    decks = {item.id: item for item in batch.decks}
    printings = {item.id: item for item in batch.source_card_printings}
    for item in batch.tournaments:
        group = groups.get(item.observation_group_id)
        if (
            group is None
            or group.tournament_id != item.id
            or group.detail != item.lineage
            or _scope(group.detail) != _scope(group.standings)
            or _scope(group.detail) != _scope(group.listing)
            or item.observed_standing_count != standing_counts[item.id]
        ):
            raise NormalizationFailure("Tournament observation evidence does not reconcile.", [])
    for item in [*batch.standings, *batch.decks, *batch.deck_cards]:
        tournament = tournaments.get(item.tournament_id)
        group = groups.get(item.observation_group_id)
        if (
            tournament is None
            or group is None
            or tournament.observation_group_id != group.id
            or _scope(group.standings) != _scope(item.lineage)
            or _snapshot(group.standings) != _snapshot(item.lineage)
        ):
            raise NormalizationFailure(
                "A normalized observation references an incoherent group.", []
            )
    for item in batch.decks:
        parent = standings.get(item.standing_id)
        if (
            parent is None
            or parent.observation_group_id != item.observation_group_id
            or item.lineage.pointer != f"{parent.lineage.pointer}/decklist"
            or parent.decklist_state in {"missing", "null"}
        ):
            raise NormalizationFailure("A normalized deck has an invalid standing reference.", [])
    if Counter(item.standing_id for item in batch.decks) != Counter(
        item.id for item in batch.standings if item.decklist_state not in {"missing", "null"}
    ):
        raise NormalizationFailure(
            "Decklist presence disagrees with normalized deck observations.", []
        )
    printing_evidence: dict[str, list[SourceEvidence]] = {}
    card_quantities: Counter[str] = Counter()
    for item in batch.deck_cards:
        parent = decks.get(item.deck_id)
        if (
            parent is None
            or parent.observation_group_id != item.observation_group_id
            or item.lineage.pointer
            != parent.lineage.pointer + json_pointer((item.category, item.ordinal))
            or (item.storage_eligible and not parent.storage_eligible)
        ):
            raise NormalizationFailure("A normalized card has an invalid deck reference.", [])
        if item.quantity is not None:
            card_quantities[parent.id] += item.quantity
        if item.source_printing_id is not None:
            target = printings.get(item.source_printing_id)
            if target is None or (
                target.provider,
                target.game,
                target.set_code,
                target.collector_number,
            ) != (item.provider, item.game, item.set_code, item.collector_number):
                raise NormalizationFailure(
                    "A normalized card has an invalid source-printing reference.", []
                )
            printing_evidence.setdefault(target.id, []).append(item.lineage)
    if any(
        item.total_valid_quantity is not None
        and item.total_valid_quantity != card_quantities[item.id]
        for item in batch.decks
    ):
        raise NormalizationFailure("Deck totals disagree with normalized card quantities.", [])
    if any(
        item.observation_count != len(printing_evidence.get(item.id, ()))
        or item.lineage not in printing_evidence.get(item.id, ())
        for item in printings.values()
    ):
        raise NormalizationFailure("Source-printing observation evidence does not reconcile.", [])
    return {
        "tournament_groups": len(groups),
        "tournament_references": len(standings) + len(decks) + len(batch.deck_cards),
        "standing_references": len(decks),
        "deck_references": len(batch.deck_cards),
        "source_printing_references": sum(map(len, printing_evidence.values())),
    }


def _reverify(raw_root: Path, original: Acquisition) -> None:
    current = load_acquisition(raw_root, original.run_id)
    expected = {item.lineage.file: item.lineage.sha256 for item in original.snapshots}
    found = {item.lineage.file: item.lineage.sha256 for item in current.snapshots}
    if current.manifest_sha256 != original.manifest_sha256 or found != expected:
        raise NormalizationFailure("Raw evidence changed during normalization.", [])


def _canonical(record: Any) -> bytes:
    return json.dumps(
        record, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")


def _write(path: Path, data: bytes) -> dict[str, Any]:
    with path.open("xb") as stream:
        stream.write(data)
    digest = hashlib.sha256(data).hexdigest()
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise NormalizationFailure("Normalized output failed read-back hash verification.", [])
    return {"sha256": digest, "bytes": len(data)}


def _write_rows(path: Path, rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {**_write(path, b"".join(_canonical(row) + b"\n" for row in rows)), "records": len(rows)}


def _summary(batch: NormalizedBatch, references: dict[str, int]) -> dict[str, Any]:
    collections = batch.collections()
    cards = {card.name for card in batch.deck_cards if card.name is not None}
    modes = {tournament.id: tournament.event_mode for tournament in batch.tournaments}
    deck_modes = Counter(modes[deck.tournament_id] for deck in batch.decks)
    return {
        "extracted_counts": batch.extracted_counts,
        "entity_counts": {name: len(records) for name, records in collections.items()},
        "total_business_entities": sum(map(len, collections.values())),
        "dispositions": {
            name: dict(Counter(record.disposition for record in rows))
            for name, rows in collections.items()
        },
        "disposition_totals": {
            state: sum(item.disposition == state for rows in collections.values() for item in rows)
            for state in ("accepted", "accepted_with_warnings", "quarantined", "rejected")
        },
        "issues_by_severity": dict(Counter(issue.severity for issue in batch.issues)),
        "issues_by_code": dict(Counter(issue.code for issue in batch.issues)),
        "references": references,
        "completion": dict(Counter(item.completion_status for item in batch.tournaments)),
        "null_placements": sum(
            "placement" in item.model_fields_set and item.placement is None
            for item in batch.standings
        ),
        "decklist_states": dict(Counter(item.decklist_state for item in batch.standings)),
        "deck_size_states": dict(Counter(item.size_status for item in batch.decks)),
        "deck_legality_states": dict(Counter(item.legality_status for item in batch.decks)),
        "deck_quantity_sum": sum(item.total_valid_quantity or 0 for item in batch.decks),
        "online_decks": deck_modes["online"],
        "in_person_decks": deck_modes["in_person"],
        "distinct_card_names": len(cards),
        "printing_name_conflicts": sum(
            item.name_status == "conflicting" for item in batch.source_card_printings
        ),
        "collector_numbers_present": sum(
            item.collector_number is not None for item in batch.deck_cards
        ),
    }


def write_normalization(raw_root: Path, interim_root: Path, run_id: str) -> Path:
    """Write a new immutable local run with input and output integrity evidence."""
    acquisition = load_acquisition(raw_root, run_id)
    started = datetime.now(UTC)
    execution_id = f"{started:%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}"
    parent = interim_root.resolve() / run_id / "normalized"
    if parent.resolve() != parent or parent.is_relative_to(raw_root.resolve()):
        raise NormalizationFailure("Normalization outputs must remain outside the raw tree.", [])
    output = parent / execution_id
    batch = None
    try:
        batch = normalize_acquisition(acquisition, started)
        references = validate_references(batch)
    except NormalizationFailure as error:
        _reverify(raw_root, acquisition)
        rejected_issues = error.issues
        if not rejected_issues and batch is not None and batch.tournaments:
            rejected_issues = [
                ValidationIssue(
                    code="normalization_integrity_failure",
                    severity="critical",
                    entity="normalization_batch",
                    observation_id=run_id,
                    source_path="",
                    lineage=batch.tournaments[0].lineage,
                    explanation=str(error),
                    stage="integrity",
                    disposition="rejected",
                )
            ]
        if rejected_issues:
            output.mkdir(parents=True, exist_ok=False)
            issues = _write_rows(
                output / "validation_issues.jsonl",
                [issue.json_record() for issue in rejected_issues],
            )
            _write(
                output / "normalization_manifest.json",
                _canonical(
                    {
                        "status": "rejected",
                        "acquisition_run_id": run_id,
                        "execution_id": execution_id,
                        "schema_version": SCHEMA_VERSION,
                        "normalization_version": NORMALIZATION_VERSION,
                        "started_at": started.isoformat(),
                        "finished_at": datetime.now(UTC).isoformat(),
                        "source_manifest_sha256": acquisition.manifest_sha256,
                        "source_hashes": {
                            item.lineage.file: item.lineage.sha256 for item in acquisition.snapshots
                        },
                        "input_hashes_reverified": True,
                        "published_business_records": 0,
                        "critical_issue_count": len(rejected_issues),
                        "outputs": {"validation_issues.jsonl": issues},
                    }
                )
                + b"\n",
            )
            raise NormalizationFailure(
                f"{error} Review diagnostics in {output}.", rejected_issues
            ) from None
        raise
    output.mkdir(parents=True, exist_ok=False)
    artifacts = {}
    for name, entities in batch.collections().items():
        records = [entity.json_record() for entity in entities]
        filename = f"{name}.jsonl"
        proof = hashlib.sha256()
        for record in records:
            stable = {
                **record,
                "processing": {
                    key: value
                    for key, value in record["processing"].items()
                    if key != "processed_at"
                },
            }
            proof.update(_canonical(stable) + b"\n")
        artifacts[filename] = {
            **_write_rows(output / filename, records),
            "stable_content_sha256": proof.hexdigest(),
        }
    artifacts["validation_issues.jsonl"] = _write_rows(
        output / "validation_issues.jsonl", [issue.json_record() for issue in batch.issues]
    )
    summary = _summary(batch, references)
    artifacts["normalization_summary.json"] = _write(
        output / "normalization_summary.json", _canonical(summary) + b"\n"
    )
    _reverify(raw_root, acquisition)
    manifest = {
        "status": "complete",
        "execution_id": execution_id,
        "acquisition_run_id": run_id,
        "schema_version": SCHEMA_VERSION,
        "normalization_version": NORMALIZATION_VERSION,
        "started_at": started.isoformat(),
        "finished_at": datetime.now(UTC).isoformat(),
        "source_manifest_sha256": acquisition.manifest_sha256,
        "source_hashes": {item.lineage.file: item.lineage.sha256 for item in acquisition.snapshots},
        "input_hashes_reverified": True,
        "groups": [item.json_record() for item in batch.groups],
        "outputs": artifacts,
        "summary": summary,
        "sharing_policy": "Local normalized records require review before any sharing.",
    }
    _write(output / "normalization_manifest.json", _canonical(manifest) + b"\n")
    return output
