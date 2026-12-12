"""Bounded scalar aggregates at normalized JSON paths."""

import math
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from typing import Any

from .equality import (
    DEFAULT_LIMITS,
    ProfileLimit,
    ProfilingLimits,
    Scalar,
    ScalarKind,
    _Budget,
    _Frequencies,
    ratio,
    scalar_key,
    scalar_size,
)
from .paths import JsonPath, serialize_path
from .reports import SHARING_WARNING, DiscoveryResult, NativeType
from .schema import _discover

STATISTICS_VERSION = "statistical-profiling/1.0"
PRIVACY_WARNING = (
    SHARING_WARNING + " Numeric summaries and small groups can disclose individual values."
)
_QUANTILES = (("p25", 1), ("median", 2), ("p75", 3))


@dataclass(frozen=True, slots=True)
class Cardinality:
    non_null_observations: int
    exact_distinct_count: int | None
    distinct_count_lower_bound: int
    uniqueness_ratio: float | None
    duplicate_excess_count: int | None
    duplicate_groups: int | None
    observations_in_duplicate_groups: int | None
    configured_tracking_limit: int
    complete: bool
    status: str
    limits: tuple[ProfileLimit, ...]

    def to_dict(self) -> dict[str, Any]:
        """Return counts and limit evidence using JSON-native containers."""
        return {**asdict(self), "limits": [asdict(issue) for issue in self.limits]}


def _cardinality(
    total: int,
    frequencies: Iterable[int],
    complete: bool,
    ceiling: int,
    limits: tuple[ProfileLimit, ...],
) -> Cardinality:
    distinct = groups = grouped = 0
    for count in frequencies:
        distinct += 1
        if count > 1:
            groups += 1
            grouped += count
    exact = complete and not limits
    return Cardinality(
        total,
        distinct if exact else None,
        distinct,
        ratio(distinct, total) if exact else None,
        total - distinct if exact else None,
        groups if exact else None,
        grouped if exact else None,
        ceiling,
        exact,
        "exact" if exact else "truncated",
        limits,
    )


@dataclass(frozen=True, slots=True)
class NumericStatistics:
    minimum: int | float | None
    maximum: int | float | None
    mean: int | float | None
    population_variance: int | float | None
    standard_deviation: float | None
    zero_count: int
    negative_count: int
    positive_count: int
    quantiles: tuple[tuple[str, int | float | None], ...]
    quantile_method: str
    quantiles_complete: bool
    retained_count: int
    limits: tuple[ProfileLimit, ...]
    unavailable_metrics: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class StringStatistics:
    empty_count: int
    whitespace_only_count: int
    min_length: int
    max_length: int
    mean_length: float


@dataclass(frozen=True, slots=True)
class BooleanStatistics:
    true_count: int
    false_count: int
    true_ratio: float | None
    false_ratio: float | None


@dataclass(frozen=True, slots=True)
class ScalarStatistics:
    native_type: ScalarKind
    observation_count: int
    cardinality: Cardinality
    summary: NumericStatistics | StringStatistics | BooleanStatistics
    complete: bool

    def to_dict(self) -> dict[str, Any]:
        """Return type-specific aggregates without scalar examples."""
        summary = asdict(self.summary)
        if isinstance(self.summary, NumericStatistics):
            summary["quantiles"] = dict(self.summary.quantiles)
            summary["limits"] = [asdict(issue) for issue in self.summary.limits]
            summary["unavailable_metrics"] = list(self.summary.unavailable_metrics)
        return {
            "native_type": self.native_type,
            "observation_count": self.observation_count,
            "cardinality": self.cardinality.to_dict(),
            "summary": summary,
            "complete": self.complete,
        }


@dataclass(frozen=True, slots=True)
class FieldStatistics:
    path: JsonPath
    cardinality: Cardinality
    types: tuple[ScalarStatistics, ...]
    complete: bool

    def to_dict(self) -> dict[str, Any]:
        """Return aggregate evidence without retained observations."""
        return {
            "path": serialize_path(self.path),
            "cardinality": self.cardinality.to_dict(),
            "types": [kind.to_dict() for kind in self.types],
            "complete": self.complete,
        }


@dataclass(frozen=True, slots=True)
class FieldProfile:
    discovery: DiscoveryResult
    fields: tuple[FieldStatistics, ...]

    @property
    def complete(self) -> bool:
        return self.discovery.complete and all(field.complete for field in self.fields)

    def to_dict(self) -> dict[str, Any]:
        """Serialize the versioned path-grain report and discovery evidence."""
        return {
            "contract_version": STATISTICS_VERSION,
            "grain": "normalized_path",
            "complete": self.complete,
            "sharing_warning": PRIVACY_WARNING,
            "discovery": self.discovery.to_dict(),
            "fields": [field.to_dict() for field in self.fields],
        }


def _json_number(value: Fraction, *, integer_group: bool) -> int | float | None:
    if integer_group and value.denominator == 1:
        # Stay below CPython's smallest configurable decimal digit guard.
        return value.numerator if value.numerator.bit_length() <= 2048 else None
    if integer_group and abs(value) > 2**53:
        return None
    try:
        result = float(value)
    except OverflowError:
        return None
    return result if math.isfinite(result) and (result or not value) else None


def _standard_deviation(variance: Fraction) -> float | None:
    with localcontext(Context(prec=40)):
        root = (Decimal(variance.numerator) / Decimal(variance.denominator)).sqrt()
    value = float(root)
    return value if math.isfinite(value) and (value or not root) else None


@dataclass(slots=True)
class _Numeric:
    count: int = 0
    minimum: int | float | None = None
    maximum: int | float | None = None
    total: int | Fraction = 0
    squares: int | Fraction = 0
    zero: int = 0
    negative: int = 0
    samples: list[int | float] = field(default_factory=list, repr=False)
    moment_limit: ProfileLimit | None = None
    sample_limit: ProfileLimit | None = None

    def add(self, value: float, budget: _Budget) -> None:
        self.count += 1
        self.zero += value == 0
        self.negative += value < 0
        size = scalar_size(value)
        if self.moment_limit is None:
            self.moment_limit = budget.check("max_scalar_bytes", size)
            if self.moment_limit is None:
                self.minimum = value if self.minimum is None else min(self.minimum, value)
                self.maximum = value if self.maximum is None else max(self.maximum, value)
                term = Fraction(value) if type(value) is float else value
                self.total += term
                self.squares += term * term
        if self.sample_limit is None:
            self.sample_limit = budget.check("max_scalar_bytes", size) or budget.check(
                "max_numeric_per_type",
                len(self.samples) + 1,
            )
            if self.sample_limit is None:
                self.sample_limit = budget.retain(size, numeric=True)
            if self.sample_limit is None:
                self.samples.append(value)

    def report(self, kind: ScalarKind, complete: bool) -> NumericStatistics:
        unavailable = []
        integer_group = kind == "integer"
        supported = complete and self.moment_limit is None
        values = {}
        if supported:
            assert self.minimum is not None and self.maximum is not None
            mean = Fraction(self.total, self.count)
            variance = Fraction(self.squares, self.count) - mean * mean
            for name, value in (
                ("minimum", Fraction(self.minimum)),
                ("maximum", Fraction(self.maximum)),
                ("mean", mean),
                ("population_variance", variance),
            ):
                values[name] = _json_number(value, integer_group=integer_group)
            values["standard_deviation"] = _standard_deviation(variance)
            unavailable.extend(name for name, value in values.items() if value is None)
        quantiles = []
        if complete and self.sample_limit is None:
            self.samples.sort()
            for name, quarter in _QUANTILES:
                index, remainder = divmod((self.count - 1) * quarter, 4)
                first = Fraction(self.samples[index])
                value = first
                if remainder:
                    value += (Fraction(self.samples[index + 1]) - first) * Fraction(remainder, 4)
                converted = _json_number(value, integer_group=integer_group)
                if converted is None:
                    unavailable.append(name)
                quantiles.append((name, converted))
        return NumericStatistics(
            values.get("minimum"),
            values.get("maximum"),
            values.get("mean"),
            values.get("population_variance"),
            values.get("standard_deviation"),
            self.zero,
            self.negative,
            self.count - self.zero - self.negative,
            tuple(quantiles),
            "exact_linear" if quantiles else "unavailable",
            bool(quantiles) and all(value is not None for _, value in quantiles),
            len(self.samples),
            tuple(
                dict.fromkeys(
                    issue for issue in (self.moment_limit, self.sample_limit) if issue is not None
                )
            ),
            tuple(unavailable),
        )


@dataclass(slots=True)
class _Text:
    empty: int = 0
    whitespace: int = 0
    smallest: int | None = None
    largest: int = 0
    total: int = 0

    def add(self, text: str) -> None:
        size = len(text)
        self.empty += size == 0
        self.whitespace += text.isspace()
        self.smallest = size if self.smallest is None else min(self.smallest, size)
        self.largest = max(self.largest, size)
        self.total += size


@dataclass(slots=True)
class _Field:
    frequencies: _Frequencies = field(default_factory=_Frequencies)
    issues: dict[ScalarKind, ProfileLimit] = field(default_factory=dict)
    numeric: dict[ScalarKind, _Numeric] = field(default_factory=dict)
    strings: _Text = field(default_factory=_Text)
    true: int = 0

    def add(self, value: Scalar, budget: _Budget) -> None:
        key = scalar_key(value)
        kind, canonical = key
        issue = self.frequencies.add((key,), budget)
        if issue is not None:
            self.issues.setdefault(kind, issue)
        if type(canonical) is bool:
            self.true += canonical
        elif isinstance(canonical, str):
            self.strings.add(canonical)
        else:
            group = self.numeric.get(kind)
            if group is None:
                self.numeric[kind] = group = _Numeric()
            group.add(canonical, budget)

    def report(
        self,
        path: JsonPath,
        histogram: tuple[tuple[NativeType, int], ...],
        complete: bool,
        ceiling: int,
    ) -> FieldStatistics:
        counts: dict[ScalarKind, list[int]] = {}
        for key, count in self.frequencies.counts.items():
            counts.setdefault(key[0][0], []).append(count)
        types = []
        for kind, count in histogram:
            if kind not in ("boolean", "integer", "number", "string"):
                continue
            issues = (self.issues[kind],) if kind in self.issues else ()
            cardinality = _cardinality(count, counts.get(kind, ()), complete, ceiling, issues)
            summary: BooleanStatistics | StringStatistics | NumericStatistics
            if kind == "boolean":
                false = count - self.true
                summary = BooleanStatistics(
                    self.true,
                    false,
                    ratio(self.true, count) if complete else None,
                    ratio(false, count) if complete else None,
                )
            elif kind == "string":
                values = self.strings
                assert values.smallest is not None
                summary = StringStatistics(
                    values.empty,
                    values.whitespace,
                    values.smallest,
                    values.largest,
                    values.total / count,
                )
            else:
                summary = self.numeric[kind].report(kind, complete)
            exact = cardinality.complete and (
                not isinstance(summary, NumericStatistics)
                or summary.quantiles_complete
                and not summary.limits
                and not summary.unavailable_metrics
            )
            types.append(ScalarStatistics(kind, count, cardinality, summary, exact))
        cardinality = _cardinality(
            sum(row.observation_count for row in types),
            self.frequencies.counts.values(),
            complete,
            ceiling,
            tuple(
                dict.fromkeys(
                    sorted(
                        self.issues.values(),
                        key=lambda issue: (issue.name, issue.attempted_count),
                    )
                )
            ),
        )
        return FieldStatistics(
            path,
            cardinality,
            tuple(types),
            cardinality.complete and all(row.complete for row in types),
        )


def profile_fields(
    records: Iterable[object],
    *,
    expected_paths: Iterable[JsonPath] = (),
    limits: ProfilingLimits = DEFAULT_LIMITS,
) -> FieldProfile:
    """Profile scalar observations and conditional missingness in one traversal."""
    budget = _Budget(limits)
    fields: dict[JsonPath, _Field] = {}

    def observe(path: JsonPath, kind: NativeType, value: object) -> None:
        if kind in ("boolean", "integer", "number", "string"):
            assert isinstance(value, (bool, int, float, str))
            accumulator = fields.get(path)
            if accumulator is None:
                fields[path] = accumulator = _Field()
            accumulator.add(value, budget)

    discovery = _discover(records, expected_paths, limits, observe)
    reports = []
    for row in discovery.schema:
        accumulator = fields.pop(row.path, None)
        if accumulator is None:
            empty = _cardinality(0, (), row.complete, limits.max_distinct_per_field, ())
            reports.append(FieldStatistics(row.path, empty, (), row.complete))
        else:
            reports.append(
                accumulator.report(
                    row.path,
                    row.type_histogram,
                    row.complete,
                    limits.max_distinct_per_field,
                )
            )
    return FieldProfile(discovery, tuple(reports))
