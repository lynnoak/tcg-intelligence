"""Synthetic key and join diagnostics at explicit logical record grains."""

import json
import random

import pytest

from tcg_intelligence.profiling import (
    EACH,
    InvalidJsonRecord,
    ProfilingLimits,
    RelationshipSpec,
    discover_candidate_keys,
    evaluate_relationship,
    evaluate_relationships,
)


def test_keys_check_singles_and_pairs_without_retaining_records() -> None:
    rows = ({"tournament": event, "rank": rank} for event in ("E1", "E2") for rank in (1, 2))
    report = discover_candidate_keys(
        rows,
        candidate_fields=[("tournament",), ("rank",)],
        collection_id="standings",
    )
    first, second, composite = report.candidates
    assert first.status == second.status == "non_unique"
    assert first.evidence.cardinality.duplicate_excess_count == 2
    assert composite.fields == (("rank",), ("tournament",))
    assert composite.status == "observed_unique_candidate"
    assert composite.evidence.cardinality.exact_distinct_count == 4
    assert composite.evidence.completeness_ratio == 1
    assert composite.to_dict()["verified_constraint"] is False


def test_key_partition_separates_null_missing_and_invalid_records() -> None:
    rows = [{}, {"a": None}, {"a": []}, {"a": False}, {"a": 0}, {"a": 0.0}, {"a": "0"}]
    candidate = discover_candidate_keys(rows, candidate_fields=[("a",)]).candidates[0]
    evidence = candidate.evidence
    assert (
        evidence.valid_key_count,
        evidence.missing_key_count,
        evidence.null_key_count,
        evidence.invalid_key_count,
    ) == (4, 1, 1, 1)
    assert evidence.cardinality.exact_distinct_count == 4
    assert candidate.status == "incomplete_key"


def test_empty_singleton_and_wildcard_key_candidates() -> None:
    assert discover_candidate_keys([], candidate_fields=[("a",)]).candidates[0].status == (
        "insufficient_evidence"
    )
    sample = [{"a": [{"key": 1}, {"key": 2}], "id": "test-key"}]
    report = discover_candidate_keys(sample, candidate_fields=[("a", EACH, "key"), ("id",)])
    assert [row.status for row in report.candidates] == [
        "unsupported_field",
        "observed_unique_candidate",
        "unsupported_field",
    ]
    assert report.candidates[0].evidence.invalid_key_count == 1


def test_nested_members_support_composites_at_record_grain() -> None:
    rows = [{"header": {"part": "001"}, "station": "A"}, {"header": None, "station": "B"}]
    evidence = (
        discover_candidate_keys(
            rows,
            candidate_fields=[("header", "part"), ("station",)],
        )
        .candidates[-1]
        .evidence
    )
    assert (evidence.valid_key_count, evidence.null_key_count) == (1, 1)


def test_candidate_search_and_retention_limits_are_reported_separately() -> None:
    report = discover_candidate_keys(
        [{"a": 1, "b": 2, "c": 3}],
        candidate_fields=[("a",), ("b",), ("c",), ("d",)],
        limits=ProfilingLimits(max_candidate_fields=3, max_composite_combinations=1),
    )
    assert len(report.candidates) == 4 and not report.complete
    assert [event.name for event in report.search_limits] == [
        "max_candidate_fields",
        "max_composite_combinations",
    ]
    assert all(row.status == "observed_unique_candidate" for row in report.candidates)
    capped = discover_candidate_keys(
        [{"a": 1}, {"a": 2}],
        candidate_fields=[("a",)],
        limits=ProfilingLimits(max_distinct_per_field=1),
    ).candidates[0]
    assert capped.status == "evaluation_truncated"
    assert capped.evidence.completeness_ratio == 1
    assert capped.evidence.cardinality.uniqueness_ratio is None


def test_required_relationship_fixture_and_null_missing_distinction() -> None:
    parent = [{"key": key} for key in ["A", "B", "B", "C"]]
    child = [{"fk": key} for key in ["A", "A", "B", "D", None]] + [{}]
    result = evaluate_relationship(
        iter(parent),
        iter(child),
        parent_fields=(("key",),),
        child_fields=(("fk",),),
    ).relationships[0]
    p, c, join = result.parent, result.child, result.join
    assert (p.total_records, p.cardinality.exact_distinct_count) == (4, 3)
    assert p.cardinality.uniqueness_ratio == 0.75
    assert p.cardinality.duplicate_excess_count == 1
    assert (c.total_records, c.valid_key_count, c.cardinality.exact_distinct_count) == (6, 4, 3)
    assert (c.null_key_count, c.missing_key_count) == (1, 1)
    assert join.shared_distinct_keys == 2 and join.distinct_inclusion_ratio == pytest.approx(2 / 3)
    assert join.matched_child_records == 3
    assert join.unmatched_valid_child_records == join.orphan_count == 1
    assert join.valid_key_join_coverage == 0.75 and join.overall_join_coverage == 0.5
    assert join.expected_inner_join_rows == 4
    assert join.maximum_parent_matches_per_child_key == 2
    assert join.average_matches_per_matched_child_record == pytest.approx(4 / 3)
    assert join.child_records_with_multiple_parent_matches == 1
    assert join.observed_cardinality == "many_to_many"


@pytest.mark.parametrize(
    ("parent", "child", "classification"),
    [
        ([1], [1], "one_to_one"),
        ([1, 2], [1, 1, 2], "one_to_many"),
        ([1, 1], [1], "many_to_one"),
        ([1, 1], [1, 1], "many_to_many"),
        ([1], [2], "no_observed_overlap"),
        ([], [1], "insufficient_evidence"),
    ],
)
def test_observed_cardinality_against_small_inner_join_reference(
    parent: list[int],
    child: list[int],
    classification: str,
) -> None:
    row = evaluate_relationship(
        parent, child, parent_fields=((),), child_fields=((),)
    ).relationships[0]
    join = row.join
    assert join.observed_cardinality == classification
    assert join.expected_inner_join_rows == sum(p == c for p in parent for c in child)
    assert join.matched_child_records == sum(c in parent for c in child)
    if classification in {"no_observed_overlap", "insufficient_evidence"}:
        assert join.maximum_parent_matches_per_child_key is None


def test_composite_relationship_matches_only_exact_typed_tuples() -> None:
    parent = [{"warehouse": "雪", "sku": key} for key in [True, 1, "001", "a", 0.0]]
    child = [{"site": "雪", "part": key} for key in [1.0, "1", "A", "001", -0.0]]
    child.append({"site": "elsewhere", "part": "001"})
    row = evaluate_relationship(
        parent,
        child,
        parent_fields=(("warehouse",), ("sku",)),
        child_fields=(("site",), ("part",)),
    ).relationships[0]
    assert row.join.expected_inner_join_rows == 2
    assert row.join.unmatched_valid_child_records == 4


def test_relationship_batch_limits_and_partial_index_do_not_fabricate_orphans() -> None:
    mappings = [RelationshipSpec((("key",),), (("key",),))] * 2
    rows = [{"key": "x"}, {"key": "y"}]
    batch = evaluate_relationships(
        iter(rows),
        iter(rows),
        mappings=iter(mappings),
        limits=ProfilingLimits(max_relationships=1, max_distinct_per_field=1),
    )
    assert batch.search_limit.name == "max_relationships"
    assert not batch.complete and len(batch.relationships) == 1
    assert batch.relationships[0].join is None
    assert batch.relationships[0].status == "evaluation_truncated"
    assert (
        evaluate_relationship(
            [],
            [],
            parent_fields=((),),
            child_fields=((),),
            limits=ProfilingLimits(max_relationships=0),
        ).relationships
        == ()
    )


def test_structural_limit_and_unsupported_shapes_are_explicit() -> None:
    row = evaluate_relationship(
        [{"key": 1}, {"key": 2}],
        [{"fk": 1}],
        parent_fields=(("key",),),
        child_fields=(("fk",),),
        limits=ProfilingLimits(max_nodes=3),
    ).relationships[0]
    assert row.join is None and row.parent_traversal_limit.name == "max_nodes"
    assert row.parent.total_records == 1 and row.parent.completeness_ratio is None
    unsupported = evaluate_relationship(
        [{"ids": [1, 2]}],
        [{"id": 1}],
        parent_fields=(("ids", EACH),),
        child_fields=(("id",),),
    ).relationships[0]
    assert unsupported.status == "unsupported_field" and unsupported.join is None
    with pytest.raises(InvalidJsonRecord):
        discover_candidate_keys(
            [{"key": 1, "unselected": float("inf")}], candidate_fields=[("key",)]
        )


def test_privacy_and_complete_results_are_stable_across_input_orders() -> None:
    rng = random.Random(2026)
    parent = [f"private-{i}@example.test" for i in range(10)]
    child = [rng.choice(parent + ["unmatched@example.test"]) for _ in range(20)]
    relation = evaluate_relationship(parent, child, parent_fields=((),), child_fields=((),))
    reordered = evaluate_relationship(
        reversed(parent),
        reversed(child),
        parent_fields=((),),
        child_fields=((),),
    )
    assert json.dumps(relation.to_dict()) == json.dumps(reordered.to_dict())
    keys = discover_candidate_keys(parent, candidate_fields=[()])
    for report in (relation, keys):
        serialized = json.dumps(report.to_dict(), allow_nan=False)
        assert json.loads(serialized) == report.to_dict()
        exported = repr(report) + serialized
        assert "@example.test" not in exported
