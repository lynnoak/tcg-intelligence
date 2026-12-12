"""Directed relationship candidates and exact join diagnostics."""

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from typing import Any, Literal

from .equality import DEFAULT_LIMITS, ProfileLimit, ProfilingLimits, _Budget, ratio
from .keys import KeyEvidence, KeyFields, _KeyCounter, _scan_keys, _validate_path
from .paths import serialize_path
from .reports import LimitEvent
from .statistics import PRIVACY_WARNING, STATISTICS_VERSION

type CardinalityClass = Literal[
    "one_to_one",
    "one_to_many",
    "many_to_one",
    "many_to_many",
    "no_observed_overlap",
    "insufficient_evidence",
]


@dataclass(frozen=True, slots=True)
class RelationshipSpec:
    """Ordered equality components from parent to child."""

    parent_fields: KeyFields
    child_fields: KeyFields


@dataclass(frozen=True, slots=True)
class JoinCoverage:
    shared_distinct_keys: int
    distinct_inclusion_ratio: float | None
    jaccard_overlap: float | None
    matched_parent_records: int
    unmatched_valid_parent_records: int
    matched_child_records: int
    unmatched_valid_child_records: int
    orphan_count: int
    valid_key_join_coverage: float | None
    overall_join_coverage: float | None
    valid_parent_key_coverage: float | None
    overall_parent_coverage: float | None
    expected_inner_join_rows: int
    average_matches_per_matched_child_record: float | None
    maximum_parent_matches_per_child_key: int | None
    child_records_with_multiple_parent_matches: int
    observed_cardinality: CardinalityClass


@dataclass(frozen=True, slots=True)
class Relationship:
    parent_collection_id: str
    child_collection_id: str
    mapping: RelationshipSpec
    parent: KeyEvidence
    child: KeyEvidence
    join: JoinCoverage | None
    status: str
    parent_traversal_limit: LimitEvent | None
    child_traversal_limit: LimitEvent | None

    @property
    def complete(self) -> bool:
        return self.parent.complete and self.child.complete

    def to_dict(self) -> dict[str, Any]:
        """Return the candidate and join evidence without example keys."""
        return {
            "contract_version": STATISTICS_VERSION,
            "grain": "logical_record_relationship",
            "direction": "parent_to_child",
            "sharing_warning": PRIVACY_WARNING,
            "parent_collection_id": self.parent_collection_id,
            "child_collection_id": self.child_collection_id,
            "parent_fields": [serialize_path(path) for path in self.mapping.parent_fields],
            "child_fields": [serialize_path(path) for path in self.mapping.child_fields],
            "parent": self.parent.to_dict(),
            "child": self.child.to_dict(),
            "join_coverage": asdict(self.join) if self.join else None,
            "status": self.status,
            "complete": self.complete,
            "verified_constraint": False,
            "parent_traversal_limit": asdict(self.parent_traversal_limit)
            if self.parent_traversal_limit
            else None,
            "child_traversal_limit": asdict(self.child_traversal_limit)
            if self.child_traversal_limit
            else None,
        }


@dataclass(frozen=True, slots=True)
class RelationshipReport:
    relationships: tuple[Relationship, ...]
    search_limit: ProfileLimit | None
    parent_traversal_limit: LimitEvent | None
    child_traversal_limit: LimitEvent | None

    @property
    def complete(self) -> bool:
        return (
            self.search_limit is None
            and self.parent_traversal_limit is None
            and self.child_traversal_limit is None
            and all(row.complete for row in self.relationships)
        )

    def to_dict(self) -> dict[str, Any]:
        """Return the bounded batch with its search completeness."""
        return {
            "contract_version": STATISTICS_VERSION,
            "grain": "logical_record_relationship_batch",
            "sharing_warning": PRIVACY_WARNING,
            "complete": self.complete,
            "search_limit": asdict(self.search_limit) if self.search_limit else None,
            "parent_traversal_limit": asdict(self.parent_traversal_limit)
            if self.parent_traversal_limit
            else None,
            "child_traversal_limit": asdict(self.child_traversal_limit)
            if self.child_traversal_limit
            else None,
            "relationships": [row.to_dict() for row in self.relationships],
        }


def _join(parent: _KeyCounter, child: _KeyCounter, p: KeyEvidence, c: KeyEvidence) -> JoinCoverage:
    pcounts = parent.counts.counts
    ccounts = child.counts.counts
    shared = matched_parent = matched_child = joined = max_parent = max_child = fanout = 0
    for key, child_count in ccounts.items():
        parent_count = pcounts[key]
        if parent_count:
            shared += 1
            matched_parent += parent_count
            matched_child += child_count
            joined += parent_count * child_count
            max_parent = max(max_parent, parent_count)
            max_child = max(max_child, child_count)
            if parent_count > 1:
                fanout += child_count
    cardinality: CardinalityClass
    if not pcounts or not ccounts:
        cardinality = "insufficient_evidence"
    elif not shared:
        cardinality = "no_observed_overlap"
    elif max_parent == 1:
        cardinality = "one_to_one" if max_child == 1 else "one_to_many"
    else:
        cardinality = "many_to_one" if max_child == 1 else "many_to_many"
    unmatched_child = c.valid_key_count - matched_child
    return JoinCoverage(
        shared,
        ratio(shared, len(ccounts)),
        ratio(shared, len(pcounts) + len(ccounts) - shared),
        matched_parent,
        p.valid_key_count - matched_parent,
        matched_child,
        unmatched_child,
        unmatched_child,
        ratio(matched_child, c.valid_key_count),
        ratio(matched_child, c.total_records),
        ratio(matched_parent, p.valid_key_count),
        ratio(matched_parent, p.total_records),
        joined,
        ratio(joined, matched_child),
        max_parent or None,
        fanout,
        cardinality,
    )


def _validate_mapping(mapping: RelationshipSpec, limits: ProfilingLimits) -> None:
    if (
        not 1
        <= len(mapping.parent_fields)
        == len(mapping.child_fields)
        <= limits.max_composite_width
    ):
        raise ValueError("Relationship mappings require equal, supported nonempty key widths")
    for path in (*mapping.parent_fields, *mapping.child_fields):
        _validate_path(path)


def evaluate_relationships(
    parent_records: Iterable[object],
    child_records: Iterable[object],
    *,
    mappings: Iterable[RelationshipSpec],
    parent_collection_id: str = "parent",
    child_collection_id: str = "child",
    limits: ProfilingLimits = DEFAULT_LIMITS,
) -> RelationshipReport:
    """Evaluate explicit directed mappings in one pass per logical collection."""
    budget = _Budget(limits)
    counters = []
    search_limit = None
    parent_counters: dict[KeyFields, _KeyCounter] = {}
    child_counters: dict[KeyFields, _KeyCounter] = {}
    for position, mapping in enumerate(mappings, 1):
        search_limit = budget.check("max_relationships", position)
        if search_limit is not None:
            break
        _validate_mapping(mapping, limits)
        parent = parent_counters.setdefault(
            mapping.parent_fields, _KeyCounter(mapping.parent_fields)
        )
        child = child_counters.setdefault(mapping.child_fields, _KeyCounter(mapping.child_fields))
        counters.append((mapping, parent, child))
    parent_event = _scan_keys(parent_records, parent_counters.values(), budget)
    child_event = _scan_keys(child_records, child_counters.values(), budget)
    relationships = []
    for mapping, parent, child in counters:
        p = parent.report(parent_event, limits)
        c = child.report(child_event, limits)
        coverage = None
        if not (p.complete and c.complete):
            status = "evaluation_truncated"
        elif parent.unsupported or child.unsupported:
            status = "unsupported_field"
        else:
            coverage = _join(parent, child, p, c)
            status = (
                "observed_overlap_candidate"
                if coverage.shared_distinct_keys
                else coverage.observed_cardinality
            )
        relationships.append(
            Relationship(
                parent_collection_id,
                child_collection_id,
                mapping,
                p,
                c,
                coverage,
                status,
                parent_event,
                child_event,
            )
        )
    return RelationshipReport(tuple(relationships), search_limit, parent_event, child_event)


def evaluate_relationship(
    parent_records: Iterable[object],
    child_records: Iterable[object],
    *,
    parent_fields: KeyFields,
    child_fields: KeyFields,
    parent_collection_id: str = "parent",
    child_collection_id: str = "child",
    limits: ProfilingLimits = DEFAULT_LIMITS,
) -> RelationshipReport:
    """Evaluate one parent-to-child mapping using the bounded batch contract."""
    return evaluate_relationships(
        parent_records,
        child_records,
        mappings=(RelationshipSpec(parent_fields, child_fields),),
        parent_collection_id=parent_collection_id,
        child_collection_id=child_collection_id,
        limits=limits,
    )
