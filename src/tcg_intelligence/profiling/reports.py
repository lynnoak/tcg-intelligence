"""Typed, deterministic payloads for offline schema discovery."""

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any, Literal

from .paths import JsonPath, display_path, serialize_path

CONTRACT_VERSION = "schema-discovery/1.0"
SHARING_WARNING = (
    "Local analysis only by default. Exact object keys in paths may contain sensitive "
    "identifiers. Review paths and aggregate disclosures before sharing."
)
type NativeType = Literal["null", "boolean", "integer", "number", "string", "object", "array"]
type PathOrigin = Literal["observed", "expected_only", "observed_and_expected"]
type BlockedCause = Literal["missing_ancestor", "null_ancestor", "wrong_container", "empty_array"]
type LimitName = Literal["max_depth", "max_paths", "max_records", "max_nodes"]


@dataclass(frozen=True, slots=True)
class CollectionSummary:
    """Observed sizes for one container type at a normalized path."""

    kind: Literal["object", "array"]
    container_count: int
    empty_count: int
    min_size: int
    max_size: int
    total_size: int


@dataclass(frozen=True, slots=True)
class SchemaField:
    """Observed shape and counts for a structural path."""

    path: JsonPath
    origin: PathOrigin
    type_histogram: tuple[tuple[NativeType, int], ...]
    observed_occurrences: int
    observed_root_records: int
    collections: tuple[CollectionSummary, ...]
    complete: bool

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible schema row payload."""
        return {
            "path": serialize_path(self.path),
            "display_path": display_path(self.path),
            "parent_path": serialize_path(self.path[:-1]) if self.path else None,
            "origin": self.origin,
            "type_histogram": dict(self.type_histogram),
            "observed_occurrences": self.observed_occurrences,
            "observed_root_records": self.observed_root_records,
            "collections": [asdict(summary) for summary in self.collections],
            "complete": self.complete,
        }


@dataclass(frozen=True, slots=True)
class BlockedBranch:
    """Count of branches that first stop at one ancestor for one reason."""

    ancestor_path: JsonPath
    cause: BlockedCause
    count: int

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible diagnostic."""
        return {
            "ancestor_path": serialize_path(self.ancestor_path),
            "cause": self.cause,
            "count": self.count,
        }


@dataclass(frozen=True, slots=True)
class MissingnessProfile:
    """Occurrence-level missingness and independent root-record reach."""

    path: JsonPath
    unit: Literal["root_record", "object_member", "array_element"]
    accepted_root_records: int
    parent_reached_root_records: int
    observed_root_records: int
    root_reach_rate: float | None
    applicable_opportunities: int | None
    absent_count: int | None
    explicit_null_count: int
    non_null_count: int
    presence_rate: float | None
    coverage_rate: float | None
    empty_object_count: int
    empty_array_count: int
    blocked_branches: tuple[BlockedBranch, ...]
    complete: bool

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible missingness row payload."""
        return {
            "path": serialize_path(self.path),
            "unit": self.unit,
            "accepted_root_records": self.accepted_root_records,
            "parent_reached_root_records": self.parent_reached_root_records,
            "observed_root_records": self.observed_root_records,
            "root_reach_rate": self.root_reach_rate,
            "applicable_opportunities": self.applicable_opportunities,
            "absent_count": self.absent_count,
            "explicit_null_count": self.explicit_null_count,
            "non_null_count": self.non_null_count,
            "presence_rate": self.presence_rate,
            "coverage_rate": self.coverage_rate,
            "empty_object_count": self.empty_object_count,
            "empty_array_count": self.empty_array_count,
            "blocked_branches": [branch.to_dict() for branch in self.blocked_branches],
            "complete": self.complete,
        }


@dataclass(frozen=True, slots=True)
class LimitEvent:
    """First attempted count or depth beyond a configured ceiling."""

    name: LimitName
    configured_limit: int
    attempted_count: int


@dataclass(frozen=True, slots=True)
class DiscoveryResult:
    """Discovery output without source-specific or run metadata."""

    schema: tuple[SchemaField, ...]
    missingness: tuple[MissingnessProfile, ...]
    accepted_root_records: int
    visited_nodes: int
    limit_event: LimitEvent | None

    @property
    def complete(self) -> bool:
        return self.limit_event is None

    @property
    def shape_fingerprint(self) -> str:
        """Hash contract version, completeness, ordered paths, origins and observed type sets."""
        shape = [
            CONTRACT_VERSION,
            self.complete,
            [
                [serialize_path(row.path), row.origin, [kind for kind, _ in row.type_histogram]]
                for row in self.schema
            ],
        ]
        return hashlib.sha256(json.dumps(shape, separators=(",", ":")).encode("ascii")).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        """Return the versioned payload without scalar observations or provenance."""
        return {
            "contract_version": CONTRACT_VERSION,
            "complete": self.complete,
            "accepted_root_records": self.accepted_root_records,
            "visited_nodes": self.visited_nodes,
            "limit_event": asdict(self.limit_event) if self.limit_event else None,
            "shape_fingerprint": self.shape_fingerprint,
            "sharing_warning": SHARING_WARNING,
            "schema": [row.to_dict() for row in self.schema],
            "missingness": [row.to_dict() for row in self.missingness],
        }
