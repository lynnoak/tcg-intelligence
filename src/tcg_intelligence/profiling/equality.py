"""Typed scalar comparison and bounded retention shared by profiling modes."""

import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

from .schema import DiscoveryLimits, InvalidJsonRecord

type ScalarKind = Literal["boolean", "integer", "number", "string"]
type Scalar = bool | int | float | str
type ScalarKey = tuple[ScalarKind, Scalar]
type KeyTuple = tuple[ScalarKey, ...]


def scalar_key(value: Scalar) -> ScalarKey:
    """Compare native types separately, with signed zero equal within numbers."""
    if type(value) is bool:
        return "boolean", value
    if type(value) is int:
        return "integer", value
    if type(value) is float and math.isfinite(value):
        return "number", value or 0.0
    if type(value) is str:
        return "string", value
    raise InvalidJsonRecord("Expected a finite non-null JSON scalar")


def scalar_size(value: Scalar) -> int:
    """Charge a conservative payload weight independent of Python object overhead."""
    if isinstance(value, str):
        return 4 * len(value)
    if type(value) is int:
        return max(1, (value.bit_length() + 7) // 8)
    return 8


def ratio(numerator: int, denominator: int) -> float | None:
    """Return an undefined ratio for an empty denominator."""
    return numerator / denominator if denominator else None


@dataclass(frozen=True, slots=True)
class ProfilingLimits(DiscoveryLimits):
    """Structural, retention and candidate evaluation ceilings."""

    max_distinct_per_field: int = 10_000
    max_distinct_total: int = 250_000
    max_numeric_per_type: int = 10_000
    max_numeric_total: int = 100_000
    max_scalar_bytes: int = 16_384
    max_retained_bytes: int = 32 * 1024 * 1024
    max_candidate_fields: int = 20
    max_composite_width: int = 2
    max_composite_combinations: int = 200
    max_relationships: int = 100

    def __post_init__(self) -> None:
        DiscoveryLimits.__post_init__(self)
        for name in (
            "max_distinct_per_field",
            "max_distinct_total",
            "max_numeric_per_type",
            "max_numeric_total",
            "max_scalar_bytes",
            "max_retained_bytes",
            "max_candidate_fields",
            "max_composite_combinations",
            "max_relationships",
        ):
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f"{name} must be a nonnegative integer")
        if type(self.max_composite_width) is not int or self.max_composite_width not in (1, 2):
            raise ValueError("max_composite_width must be 1 or 2")


DEFAULT_LIMITS = ProfilingLimits()


@dataclass(frozen=True, slots=True)
class ProfileLimit:
    name: str
    configured_limit: int
    attempted_count: int


@dataclass(slots=True)
class _Budget:
    limits: ProfilingLimits
    distinct: int = 0
    numeric: int = 0
    retained_bytes: int = 0

    def check(self, name: str, attempted: int) -> ProfileLimit | None:
        ceiling = getattr(self.limits, name)
        return ProfileLimit(name, ceiling, attempted) if attempted > ceiling else None

    def retain(self, size: int, *, numeric: bool = False) -> ProfileLimit | None:
        category = "numeric" if numeric else "distinct"
        count = self.numeric if numeric else self.distinct
        issue = self.check(f"max_{category}_total", count + 1) or self.check(
            "max_retained_bytes",
            self.retained_bytes + size,
        )
        if issue is None:
            self.retained_bytes += size
            if numeric:
                self.numeric += 1
            else:
                self.distinct += 1
        return issue


@dataclass(slots=True)
class _Frequencies:
    counts: Counter[KeyTuple] = field(default_factory=Counter, repr=False)

    def add(self, key: KeyTuple, budget: _Budget) -> ProfileLimit | None:
        sizes = [scalar_size(value) for _, value in key]
        issue = budget.check("max_scalar_bytes", max(sizes))
        if issue is not None:
            return issue
        if key not in self.counts:
            issue = budget.check("max_distinct_per_field", len(self.counts) + 1)
            if issue is None:
                issue = budget.retain(sum(sizes))
            if issue is not None:
                return issue
        self.counts[key] += 1
        return None
