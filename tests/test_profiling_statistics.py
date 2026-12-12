"""Synthetic evidence for generic scalar profiling and bounded retention."""

import json
import statistics

import pytest

from tcg_intelligence.profiling import EACH, ProfilingLimits, profile_fields


def test_empty_and_expected_only_fields() -> None:
    assert profile_fields(iter(())).fields == ()
    result = profile_fields([{}], expected_paths=[("optional",)])
    optional = result.fields[1]
    assert optional.types == ()
    assert optional.cardinality.exact_distinct_count == 0
    assert optional.cardinality.uniqueness_ratio is None
    assert result.discovery.missingness[1].absent_count == 1


@pytest.mark.parametrize("values", [[42], [-2, 0, 4, 8], [1e16, 1e16 + 2, 1e16 + 4]])
def test_numeric_population_moments_against_reference(values: list[float]) -> None:
    row = profile_fields(iter(values)).fields[0].types[0]
    summary = row.summary
    assert (summary.minimum, summary.maximum) == (min(values), max(values))
    assert summary.mean == statistics.mean(values)
    assert summary.population_variance == pytest.approx(statistics.pvariance(values))
    assert summary.standard_deviation == pytest.approx(statistics.pstdev(values))
    assert dict(summary.quantiles)["median"] == statistics.median(values)
    assert summary.zero_count == values.count(0)
    assert summary.negative_count == sum(value < 0 for value in values)
    assert summary.positive_count == sum(value > 0 for value in values)
    assert row.complete


def test_quantiles_interpolate_at_position_n_minus_one_times_probability() -> None:
    summary = profile_fields([0, 10, 20, 30]).fields[0].types[0].summary
    assert dict(summary.quantiles) == {"p25": 7.5, "median": 15, "p75": 22.5}


def test_large_integers_remain_exact_or_report_unavailable() -> None:
    large = 2**80
    summary = profile_fields([large, large + 1]).fields[0].types[0].summary
    assert (summary.minimum, summary.maximum) == (large, large + 1)
    assert summary.mean is None
    assert "mean" in summary.unavailable_metrics
    assert summary.population_variance == 0.25
    exact = profile_fields([large, large + 2]).fields[0].types[0].summary
    assert exact.mean == large + 1 and type(exact.mean) is int
    assert dict(exact.quantiles)["median"] == large + 1


@pytest.mark.parametrize("magnitude", [1e308, 1e-300])
def test_extreme_float_variance_keeps_representable_standard_deviation(magnitude: float) -> None:
    result = profile_fields([-magnitude, magnitude])
    summary = result.fields[0].types[0].summary
    assert summary.mean == 0 and summary.population_variance is None
    assert summary.standard_deviation == magnitude
    assert summary.unavailable_metrics == ("population_variance",)
    json.dumps(result.to_dict(), allow_nan=False)


def test_mixed_types_and_unicode_keep_occurrence_and_missingness_grains() -> None:
    records = [
        {
            "rows": [
                {"v": value} for value in [True, False, 1, 1.0, "1", "001", "雪", "", "  ", None]
            ]
        },
        {"rows": [{}]},
        {"rows": []},
    ]
    result = profile_fields(iter(records))
    row = next(field for field in result.fields if field.path == ("rows", EACH, "v"))
    stats = {part.native_type: part for part in row.types}
    assert row.cardinality.exact_distinct_count == 9
    assert row.cardinality.duplicate_excess_count == 0
    boolean = stats["boolean"].summary
    assert (boolean.true_count, boolean.false_count, boolean.true_ratio) == (1, 1, 0.5)
    text = stats["string"].summary
    assert (text.empty_count, text.whitespace_only_count, text.min_length, text.max_length) == (
        1,
        1,
        0,
        3,
    )
    assert text.mean_length == 1.4
    missingness = next(field for field in result.discovery.missingness if field.path == row.path)
    assert (
        missingness.applicable_opportunities,
        missingness.absent_count,
        missingness.explicit_null_count,
    ) == (11, 1, 1)


def test_signed_zero_collapses_and_unicode_and_case_remain_exact() -> None:
    row = profile_fields([-0.0, 0.0, 0, "A", "a", "é", "e\u0301", "001", "1"]).fields[0]
    evidence = row.cardinality
    assert (evidence.exact_distinct_count, evidence.duplicate_excess_count) == (8, 1)
    assert (evidence.duplicate_groups, evidence.observations_in_duplicate_groups) == (1, 2)


def test_per_field_cardinality_cap_preserves_exact_independent_numeric_statistics() -> None:
    result = profile_fields(range(12), limits=ProfilingLimits(max_distinct_per_field=3))
    card = result.fields[0].cardinality
    assert card.exact_distinct_count is None and card.distinct_count_lower_bound == 3
    assert card.uniqueness_ratio is None and card.duplicate_excess_count is None
    assert card.limits[0].name == "max_distinct_per_field"
    assert result.fields[0].types[0].summary.mean == 5.5
    assert result.fields[0].types[0].summary.quantiles_complete
    assert not result.complete and result.discovery.complete


@pytest.mark.parametrize(
    ("limits", "expected_limit"),
    [
        (ProfilingLimits(max_numeric_per_type=1), "max_numeric_per_type"),
        (ProfilingLimits(max_numeric_total=1), "max_numeric_total"),
    ],
)
def test_quantile_caps(limits: ProfilingLimits, expected_limit: str) -> None:
    summary = profile_fields([1, 2, 3], limits=limits).fields[0].types[0].summary
    assert summary.mean == 2 and summary.retained_count == 1
    assert summary.quantiles == () and not summary.quantiles_complete
    assert summary.limits[0].name == expected_limit


def test_global_distinct_and_byte_caps_and_large_scalar_limit() -> None:
    global_result = profile_fields(
        [{"a": "x", "b": "y"}], limits=ProfilingLimits(max_distinct_total=1)
    )
    assert global_result.fields[-1].cardinality.limits[0].name == "max_distinct_total"
    for limits, reason in (
        (ProfilingLimits(max_scalar_bytes=3), "max_scalar_bytes"),
        (ProfilingLimits(max_retained_bytes=3), "max_retained_bytes"),
    ):
        row = profile_fields(["private"], limits=limits).fields[0]
        assert row.cardinality.exact_distinct_count is None
        assert row.cardinality.distinct_count_lower_bound == 0
        assert row.cardinality.limits[0].name == reason
        assert row.types[0].summary.mean_length == 7


def test_structural_cutoff_does_not_report_exact_partial_statistics() -> None:
    result = profile_fields([1, 2], limits=ProfilingLimits(max_nodes=1))
    row = result.fields[0]
    assert not result.complete and result.discovery.limit_event.name == "max_nodes"
    assert row.cardinality.exact_distinct_count is None
    assert row.types[0].summary.mean is None
    assert row.types[0].observation_count == 1


def test_complete_serialization_is_stable_without_private_values() -> None:
    sample = [{"name": "student@example.test", "n": -0.0}, {"n": 0.0, "name": "PRIVATE-ID"}]
    result = profile_fields(sample)
    serialized = json.dumps(result.to_dict(), allow_nan=False)
    assert json.loads(serialized) == result.to_dict()
    assert serialized == json.dumps(profile_fields(reversed(sample)).to_dict(), allow_nan=False)
    assert "student@example.test" not in repr(result) + serialized
    assert "PRIVATE-ID" not in repr(result) + serialized
