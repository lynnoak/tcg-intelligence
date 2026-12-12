"""Candidate key and duplicate evidence at caller-defined record grain."""

from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from itertools import combinations
from typing import Any, Literal

from .equality import (
    DEFAULT_LIMITS,
    ProfileLimit,
    ProfilingLimits,
    ScalarKey,
    _Budget,
    _Frequencies,
    ratio,
    scalar_key,
)
from .paths import EACH, JsonPath, path_sort_key, serialize_path
from .reports import LimitEvent
from .schema import _scan
from .statistics import PRIVACY_WARNING, STATISTICS_VERSION, Cardinality, _cardinality

type KeyFields = tuple[JsonPath, ...]
type Unusable = Literal["missing", "null", "invalid"]
type KeyStatus = Literal[
    "observed_unique_candidate",
    "non_unique",
    "incomplete_key",
    "unsupported_field",
    "insufficient_evidence",
    "evaluation_truncated",
]
_MISSING = object()


@dataclass(frozen=True, slots=True)
class KeyEvidence:
    total_records: int
    valid_key_count: int
    missing_key_count: int
    null_key_count: int
    invalid_key_count: int
    completeness_ratio: float | None
    cardinality: Cardinality
    complete: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize counts and exactness independently of retained keys."""
        return {**asdict(self), "cardinality": self.cardinality.to_dict()}


@dataclass(frozen=True, slots=True)
class CandidateKey:
    collection_id: str
    fields: KeyFields
    evidence: KeyEvidence
    status: KeyStatus
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Return a candidate report with aggregate counts only."""
        return {
            "collection_id": self.collection_id,
            "fields": [serialize_path(path) for path in self.fields],
            "evidence": self.evidence.to_dict(),
            "status": self.status,
            "reasons": list(self.reasons),
            "verified_constraint": False,
        }


@dataclass(frozen=True, slots=True)
class CandidateKeys:
    candidates: tuple[CandidateKey, ...]
    search_limits: tuple[ProfileLimit, ...]
    traversal_limit: LimitEvent | None

    @property
    def complete(self) -> bool:
        return (
            not self.search_limits
            and self.traversal_limit is None
            and all(candidate.evidence.complete for candidate in self.candidates)
        )

    def to_dict(self) -> dict[str, Any]:
        """Return versioned key diagnostics without raw key tuples."""
        return {
            "contract_version": STATISTICS_VERSION,
            "grain": "logical_record",
            "complete": self.complete,
            "sharing_warning": PRIVACY_WARNING,
            "search_limits": [asdict(issue) for issue in self.search_limits],
            "traversal_limit": asdict(self.traversal_limit) if self.traversal_limit else None,
            "candidates": [candidate.to_dict() for candidate in self.candidates],
        }


def _validate_path(path: JsonPath) -> None:
    if not isinstance(path, tuple) or any(
        type(step) is not str and step is not EACH for step in path
    ):
        raise ValueError("Key fields must be typed paths of string keys and EACH")


def _component(value: object, path: JsonPath) -> ScalarKey | Unusable:
    for step in path:
        if value is None:
            return "null"
        if not isinstance(value, dict):
            return "invalid"
        value = value.get(step, _MISSING)
        if value is _MISSING:
            return "missing"
    if value is None:
        return "null"
    if isinstance(value, (bool, int, float, str)):
        return scalar_key(value)
    return "invalid"


@dataclass(slots=True)
class _KeyCounter:
    fields: KeyFields
    counts: _Frequencies = field(default_factory=_Frequencies)
    valid: int = 0
    missing: int = 0
    null: int = 0
    invalid: int = 0
    retention_limit: ProfileLimit | None = None

    @property
    def unsupported(self) -> bool:
        return any(EACH in path for path in self.fields)

    def add(
        self,
        record: object,
        budget: _Budget,
        cache: dict[JsonPath, ScalarKey | Unusable],
    ) -> None:
        if self.unsupported:
            self.invalid += 1
            return
        parts = []
        flags = set()
        for path in self.fields:
            if path not in cache:
                cache[path] = _component(record, path)
            part = cache[path]
            if isinstance(part, tuple):
                parts.append(part)
            else:
                flags.add(part)
        if "invalid" in flags:
            self.invalid += 1
        elif "missing" in flags:
            self.missing += 1
        elif "null" in flags:
            self.null += 1
        else:
            self.valid += 1
            if self.retention_limit is None:
                self.retention_limit = self.counts.add(tuple(parts), budget)

    def report(self, event: LimitEvent | None, limits: ProfilingLimits) -> KeyEvidence:
        total = self.valid + self.missing + self.null + self.invalid
        cardinality = _cardinality(
            self.valid,
            self.counts.counts.values(),
            event is None,
            limits.max_distinct_per_field,
            (self.retention_limit,) if self.retention_limit is not None else (),
        )
        return KeyEvidence(
            total,
            self.valid,
            self.missing,
            self.null,
            self.invalid,
            ratio(self.valid, total) if event is None else None,
            cardinality,
            cardinality.complete,
        )


def _scan_keys(
    records: Iterable[object],
    counters: Iterable[_KeyCounter],
    budget: _Budget,
) -> LimitEvent | None:
    selected = tuple(counters)

    def finish_record(record: object) -> None:
        cache: dict[JsonPath, ScalarKey | Unusable] = {}
        for counter in selected:
            counter.add(record, budget, cache)

    _, event = _scan(records, (), budget.limits, finish_record=finish_record)
    return event


def _candidate(counter: _KeyCounter, evidence: KeyEvidence, collection_id: str) -> CandidateKey:
    status: KeyStatus
    reasons = []
    if not evidence.complete:
        status = "evaluation_truncated"
        reasons.append("A traversal or retention ceiling limited the evidence")
    elif counter.unsupported:
        status = "unsupported_field"
        reasons.append("Array wildcard paths do not define one value per logical record")
    elif not evidence.total_records:
        status = "insufficient_evidence"
        reasons.append("No logical records were supplied")
    elif evidence.valid_key_count != evidence.total_records:
        status = "incomplete_key"
        reasons.append("Some records have missing, null or invalid key components")
    elif evidence.cardinality.duplicate_excess_count:
        status = "non_unique"
        reasons.append("Duplicate typed key tuples were observed")
    else:
        status = "observed_unique_candidate"
        reasons.append("Unique and non-null in this sample; requires independent verification")
    return CandidateKey(collection_id, counter.fields, evidence, status, tuple(reasons))


def discover_candidate_keys(
    records: Iterable[object],
    *,
    candidate_fields: Iterable[JsonPath],
    collection_id: str = "records",
    limits: ProfilingLimits = DEFAULT_LIMITS,
) -> CandidateKeys:
    """Evaluate bounded singles and pairs from explicitly selected record fields."""
    budget = _Budget(limits)
    fields = set()
    issues = []
    for position, path in enumerate(candidate_fields, start=1):
        issue = budget.check("max_candidate_fields", position)
        if issue is not None:
            issues.append(issue)
            break
        _validate_path(path)
        fields.add(path)
    ordered = sorted(fields, key=path_sort_key)
    counters = [_KeyCounter((path,)) for path in ordered]
    if limits.max_composite_width == 2:
        for position, pair in enumerate(combinations(ordered, 2), start=1):
            issue = budget.check("max_composite_combinations", position)
            if issue is not None:
                issues.append(issue)
                break
            counters.append(_KeyCounter(pair))
    event = _scan_keys(records, counters, budget)
    return CandidateKeys(
        tuple(
            _candidate(counter, counter.report(event, limits), collection_id)
            for counter in counters
        ),
        tuple(issues),
        event,
    )
