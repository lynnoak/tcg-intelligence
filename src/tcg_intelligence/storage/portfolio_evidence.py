"""Portable minimized portfolio evidence and its existing-loader adapter."""

import json
import re
from collections import Counter
from datetime import date
from hashlib import sha256
from pathlib import Path
from typing import Literal

from pydantic import model_validator

from tcg_intelligence.adapters.card_sampling import Event, Pilot
from tcg_intelligence.adapters.limitless import (
    BASE_URL,
    PROVIDER,
    RUN_ID_PATTERN,
    Acquisition,
    Lineage,
    Snapshot,
)
from tcg_intelligence.models.common import (
    NORMALIZATION_VERSION,
    SCHEMA_VERSION,
    Contract,
    Count,
    Digest,
    PositiveCount,
    UtcDatetime,
    identity,
)
from tcg_intelligence.normalization.limitless import normalize_acquisition
from tcg_intelligence.normalization.workflow import validate_references
from tcg_intelligence.profiling import strict_json_loads
from tcg_intelligence.validation.portfolio import (
    COHORT_POLICY,
    EVENT_LIMIT,
    PLACEMENT_LIMIT,
    REQUEST_LIMIT,
    SEED,
    WEEKLY_LIMIT,
    WEEKS,
)

from .artifact_reader import (
    MAX_ARTIFACT_BYTES,
    STORAGE_VERSION,
    ArtifactBatch,
    ArtifactError,
    _read,
    _stable,
)

FORMAT = "limitless-portfolio-minimized/1"
PAYLOAD = "observations.json"


class Entry(Contract):
    category: Literal["pokemon", "trainer", "energy"]
    set_code: str | None
    collector_number: str | None
    quantity: PositiveCount


class StandingEvidence(Contract):
    source_offset: Count
    deck_state: Literal["missing", "invalid", "eligible"]
    structurally_valid: bool
    cards: list[Entry]

    @model_validator(mode="after")
    def check_deck(self) -> "StandingEvidence":
        eligible = self.deck_state == "eligible"
        if eligible and (
            not self.structurally_valid or sum(card.quantity for card in self.cards) != 60
        ):
            raise ValueError("An eligible minimized deck must reconcile to 60 cards.")
        if not eligible and self.cards or self.deck_state == "missing" and self.structurally_valid:
            raise ValueError("Discarded decklists cannot retain card entries.")
        return self


class TournamentEvidence(Contract):
    source_event_id: str
    scheduled_start: UtcDatetime
    reported_participants: Count | None
    listing_page: PositiveCount
    listing_sha256: Digest
    detail_sha256: Digest
    standings_sha256: Digest
    observed_standings: Count
    missing_placements: Count
    invalid_placements: Count
    out_of_range_placements: Count
    placement_collisions: dict[str, PositiveCount]
    standings: list[StandingEvidence]

    @model_validator(mode="after")
    def verify_counts(self) -> "TournamentEvidence":
        offsets = {row.source_offset for row in self.standings}
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", self.source_event_id)
            or len(offsets) != len(self.standings)
            or len(offsets) > PLACEMENT_LIMIT
            or any(offset >= self.observed_standings for offset in offsets)
            or any(
                not re.fullmatch(r"[1-9][0-9]?", rank) or int(rank) > PLACEMENT_LIMIT or count < 2
                for rank, count in self.placement_collisions.items()
            )
            or len(offsets) + len(self.placement_collisions) > PLACEMENT_LIMIT
            or self.observed_standings
            != len(offsets)
            + self.missing_placements
            + self.invalid_placements
            + self.out_of_range_placements
            + sum(self.placement_collisions.values())
        ):
            raise ValueError("Minimized standings and placement counts do not reconcile.")
        return self

    def coverage(self) -> dict:
        """Return counts without player data or rank."""
        available = sum(row.deck_state != "missing" for row in self.standings)
        return {
            "observed_standings": self.observed_standings,
            "qualifying_top64": len(self.standings),
            "excluded_standings": self.observed_standings - len(self.standings),
            "missing_placements": self.missing_placements,
            "invalid_placements": self.invalid_placements,
            "out_of_range_placements": self.out_of_range_placements,
            "duplicate_placement_groups": len(self.placement_collisions),
            "conflicting_placement_rows": sum(self.placement_collisions.values()),
            "placement_collisions": self.placement_collisions,
            "available_top64_decklists": available,
            "missing_top64_decklists": len(self.standings) - available,
            "structurally_valid_top64_decklists": sum(
                row.structurally_valid for row in self.standings
            ),
            "eligible_top64_decks": sum(row.deck_state == "eligible" for row in self.standings),
        }


class RequestEvidence(Contract):
    operation: Literal["listings", "details", "standings"]
    status: int | None
    response_sha256: Digest | None

    @model_validator(mode="after")
    def verify_receipt(self) -> "RequestEvidence":
        if (self.status == 200) != (self.response_sha256 is not None):
            raise ValueError("A successful source request requires a response digest.")
        if self.status is not None and not 100 <= self.status <= 599:
            raise ValueError("Invalid source request status.")
        return self


class Candidate(Contract):
    source_event_id: str
    scheduled_start: UtcDatetime
    outcome: Literal["observed", "in_person", "unknown_mode", "detail_changed", "uninspected"]
    listing_page: PositiveCount
    listing_sha256: Digest
    detail_sha256: Digest | None = None


class Manifest(Contract):
    schema_version: Literal[1] = 1
    format: Literal["limitless-portfolio-minimized/1"] = FORMAT
    selection_policy: Literal["portfolio-v1/top64"] = COHORT_POLICY
    normalization_version: Literal["limitless-normalization/1"] = NORMALIZATION_VERSION
    processing_version: Literal["portfolio-minimization/1"] = "portfolio-minimization/1"
    provider: Literal["limitless_play"] = PROVIDER
    game: Literal["PTCG"] = "PTCG"
    tournament_format: Literal["STANDARD"] = "STANDARD"
    event_mode: Literal["online"] = "online"
    context: Literal["synthetic", "real"]
    acquisition_id: str
    acquired_at: UtcDatetime
    processed_at: UtcDatetime
    start: date
    end_exclusive: date
    weeks: Literal[13] = WEEKS
    seed: Literal[2026] = SEED
    weekly_limit: Literal[5] = WEEKLY_LIMIT
    event_limit: Literal[65] = EVENT_LIMIT
    standing_limit: Literal[64] = PLACEMENT_LIMIT
    request_limit: PositiveCount
    page_limit: PositiveCount
    requests: list[RequestEvidence]
    candidates: list[Candidate]
    discovery_complete: bool
    observation_complete: bool
    payload_sha256: Digest
    payload_bytes: Count

    @model_validator(mode="after")
    def verify_scope(self) -> "Manifest":
        plan = Pilot.portfolio(self.end_exclusive)
        weekly = Counter(
            Event(row.source_event_id, row.scheduled_start).week for row in self.candidates
        )
        if (
            not re.fullmatch(RUN_ID_PATTERN, self.acquisition_id)
            or self.processed_at < self.acquired_at
            or plan.start != self.start
            or self.request_limit > REQUEST_LIMIT
            or self.page_limit > REQUEST_LIMIT
            or sum(r.operation == "listings" and r.status == 200 for r in self.requests)
            > self.page_limit
            or len(self.requests) > self.request_limit
            or len(self.candidates) > EVENT_LIMIT
            or len({row.source_event_id for row in self.candidates}) != len(self.candidates)
            or any(count > WEEKLY_LIMIT for count in weekly.values())
            or any(
                not (
                    re.fullmatch(r"[A-Za-z0-9_-]{1,100}", row.source_event_id)
                    and self.start <= row.scheduled_start.date() < self.end_exclusive
                    and (row.detail_sha256 is not None) == (row.outcome != "uninspected")
                )
                for row in self.candidates
            )
            or self.observation_complete
            != (
                self.discovery_complete
                and all(row.outcome != "uninspected" for row in self.candidates)
            )
        ):
            raise ValueError("Minimized manifest or portfolio scope is inconsistent.")
        return self


class Observations(Contract):
    events: list[TournamentEvidence]


def _encode(model: Contract) -> bytes:
    return (
        json.dumps(model.model_dump(mode="json"), sort_keys=True, ensure_ascii=False) + "\n"
    ).encode()


def write_evidence(directory: Path, observations: Observations, **metadata: object) -> Manifest:
    """Create a minimized archive and write the manifest last as its completion marker."""
    payload = _encode(observations)
    manifest = Manifest(
        payload_sha256=sha256(payload).hexdigest(), payload_bytes=len(payload), **metadata
    )
    _validate_evidence(manifest, observations)
    directory.mkdir(parents=False, exist_ok=False)
    (directory / PAYLOAD).write_bytes(payload)
    (directory / "manifest.json").write_bytes(_encode(manifest))
    return manifest


def _validate_evidence(manifest: Manifest, observations: Observations) -> None:
    observed = [row for row in manifest.candidates if row.outcome == "observed"]
    if [
        (r.source_event_id, r.scheduled_start, r.listing_page, r.listing_sha256, r.detail_sha256)
        for r in observed
    ] != [
        (r.source_event_id, r.scheduled_start, r.listing_page, r.listing_sha256, r.detail_sha256)
        for r in observations.events
    ]:
        raise ArtifactError("Minimized observations do not match the sampled candidates.")
    hashes = {
        op: Counter(
            r.response_sha256 for r in manifest.requests if r.operation == op and r.status == 200
        )
        for op in ("listings", "details", "standings")
    }
    # Repeated payload hashes are possible. Check multiplicities for per-event requests.
    details = Counter(r.detail_sha256 for r in manifest.candidates if r.detail_sha256)
    standings = Counter(r.standings_sha256 for r in observations.events)
    listing_pages = [
        r.response_sha256
        for r in manifest.requests
        if r.operation == "listings" and r.status == 200
    ]
    if (
        details - hashes["details"]
        or standings - hashes["standings"]
        or any(
            row.listing_page > len(listing_pages)
            or row.listing_sha256 != listing_pages[row.listing_page - 1]
            for row in manifest.candidates
        )
    ):
        raise ArtifactError("Original response hashes disagree with the retained request ledger.")


def read_portfolio(directory: Path) -> tuple[Manifest, ArtifactBatch]:
    """Verify minimized evidence and normalize it for the existing loader."""
    directory = directory.absolute()
    if directory.resolve() != directory or not directory.is_dir():
        raise ArtifactError("Minimized evidence directory must exist and must not be redirected.")
    if {path.name for path in directory.iterdir()} != {"manifest.json", PAYLOAD}:
        raise ArtifactError("Minimized evidence inventory is missing or unexpected.")
    manifest_bytes = _read(directory, "manifest.json")
    declared = strict_json_loads(manifest_bytes)
    if not isinstance(declared, dict) or set(declared) != set(Manifest.model_fields):
        raise ArtifactError("Minimized manifest fields are missing or unexpected.")
    manifest = Manifest.model_validate_json(manifest_bytes)
    payload = _read(directory, PAYLOAD)
    if (
        len(payload) != manifest.payload_bytes
        or sha256(payload).hexdigest() != manifest.payload_sha256
    ):
        raise ArtifactError("Minimized evidence hash or byte count failed.")
    strict_json_loads(payload, max_bytes=MAX_ARTIFACT_BYTES)
    observations = Observations.model_validate_json(payload)
    _validate_evidence(manifest, observations)
    if not manifest.observation_complete or not observations.events:
        raise ArtifactError("An incomplete or empty portfolio acquisition cannot publish.")
    manifest_hash = sha256(manifest_bytes).hexdigest()
    acquisition = _as_acquisition(manifest, observations, manifest_hash)
    normalized = normalize_acquisition(
        acquisition,
        manifest.processed_at,
        top64=True,
        minimized_coverage={row.source_event_id: row.coverage() for row in observations.events},
    )
    references = validate_references(normalized)
    logical = normalized.collections()
    stable = [sha256(b"".join(map(_stable, rows))).hexdigest() for rows in logical.values()]
    batch_id = identity(
        "portfolio-ingestion",
        manifest.context,
        manifest.acquisition_id,
        FORMAT,
        COHORT_POLICY,
        NORMALIZATION_VERSION,
        SCHEMA_VERSION,
        STORAGE_VERSION,
        manifest.payload_sha256,
        *stable,
    )
    return manifest, ArtifactBatch(
        manifest.acquisition_id,
        manifest.acquisition_id,
        PROVIDER,
        batch_id,
        normalized,
        {
            "normalization_execution_id": manifest.acquisition_id,
            "manifest_sha256": manifest_hash,
            "source_manifest_sha256": manifest_hash,
            "artifact_hashes": {PAYLOAD: manifest.payload_sha256},
            "started_at": manifest.acquired_at.isoformat(),
        },
        references,
    )


def _as_acquisition(
    manifest: Manifest, observations: Observations, manifest_hash: str
) -> Acquisition:
    stamp = manifest.acquired_at.isoformat()

    def snapshot(
        kind: str, key: str | None, endpoint: str, file: str, digest: str, payload: object
    ) -> Snapshot:
        lineage = Lineage(
            PROVIDER, "PTCG", manifest.acquisition_id, endpoint, file, digest, key, None, "", stamp
        )
        return Snapshot(kind, lineage, payload, 200, ())

    snapshots = [
        snapshot(
            "games",
            None,
            BASE_URL + "/tournaments",
            PAYLOAD,
            manifest.payload_sha256,
            [{"id": "PTCG"}],
        )
    ]
    for event in observations.events:
        key = event.source_event_id
        detail = {
            "id": key,
            "game": "PTCG",
            "format": "STANDARD",
            "isOnline": True,
            "date": event.scheduled_start.isoformat(),
        }
        if event.reported_participants is not None:
            detail["players"] = event.reported_participants
        standings = []
        for standing in event.standings:
            deck: dict = {"pokemon": [], "trainer": [], "energy": []}
            for card in standing.cards:
                row = {"count": card.quantity}
                if card.set_code is not None:
                    row["set"] = card.set_code
                if card.collector_number is not None:
                    row["number"] = card.collector_number
                deck[card.category].append(row)
            standings.append({"decklist": deck if standing.deck_state == "eligible" else None})
        snapshots.extend(
            [
                snapshot(
                    "listings",
                    key,
                    BASE_URL + "/tournaments",
                    f"minimized/{key}/listing.json",
                    event.listing_sha256,
                    [detail],
                ),
                snapshot(
                    "details",
                    key,
                    f"{BASE_URL}/tournaments/{key}/details",
                    f"minimized/{key}/detail.json",
                    event.detail_sha256,
                    detail,
                ),
                snapshot(
                    "standings",
                    key,
                    f"{BASE_URL}/tournaments/{key}/standings",
                    f"minimized/{key}/standings.json",
                    event.standings_sha256,
                    standings,
                ),
            ]
        )
    return Acquisition(
        manifest.acquisition_id,
        stamp,
        stamp,
        "PTCG",
        manifest_hash,
        tuple(event.source_event_id for event in observations.events),
        tuple(request.status for request in manifest.requests),
        tuple(snapshots),
    )
