"""Synthetic, offline coverage for source-independent schema discovery."""

import json
from collections.abc import Iterator

import pytest

from tcg_intelligence.profiling import (
    EACH,
    DiscoveryLimits,
    InputRecord,
    InvalidJsonRecord,
    StrictJsonError,
    discover_schema,
    display_path,
    json_pointer,
    serialize_path,
    strict_json_loads,
)


def test_empty_input_and_expected_root() -> None:
    empty = discover_schema(iter(()))
    assert empty.complete and empty.schema == empty.missingness == ()
    result = discover_schema([], expected_paths=[(), ("optional",)])
    assert [row.origin for row in result.schema] == ["expected_only", "expected_only"]
    assert all(row.applicable_opportunities == 0 for row in result.missingness)
    assert all(row.coverage_rate is None for row in result.missingness)


def test_mixed_roots_and_native_types() -> None:
    roots = strict_json_loads('[true,1,1.0,1e0,"1","001",null,{},[],false]')
    result = discover_schema(iter(roots), expected_paths=[()])
    root = result.schema[0]
    assert root.origin == "observed_and_expected"
    assert dict(root.type_histogram) == {
        "null": 1,
        "boolean": 2,
        "integer": 1,
        "number": 2,
        "string": 2,
        "object": 1,
        "array": 1,
    }
    assert root.observed_occurrences == root.observed_root_records == 10
    profile = result.missingness[0]
    assert profile.unit == "root_record"
    assert profile.coverage_rate == 0.9 and profile.root_reach_rate == 1
    assert profile.empty_array_count == profile.empty_object_count == 1


def test_ragged_array_is_one_root_and_uses_wildcards() -> None:
    value = [[1, None], [], 2, {"mixed": [True]}, None]
    result = discover_schema([value])
    rows = {row.path: row for row in result.schema}
    profiles = {row.path: row for row in result.missingness}
    assert result.accepted_root_records == 1
    assert discover_schema(value).accepted_root_records == 5
    assert rows[EACH, EACH].observed_occurrences == 2
    assert rows[EACH, "mixed", EACH].type_histogram == (("boolean", 1),)
    collection = rows[EACH,].collections[1]
    assert (collection.container_count, collection.empty_count) == (2, 1)
    assert (collection.min_size, collection.max_size, collection.total_size) == (0, 2, 2)
    assert profiles[EACH, EACH].absent_count == 0
    assert profiles[EACH, EACH].explicit_null_count == 1
    assert profiles[EACH, EACH].parent_reached_root_records == 1


def test_typed_paths_round_trip_exact_keys_and_separate_pointer() -> None:
    keys = ("", "a.b", "a[b]", "*", "[*]", "a/b", "a~b", "x y", "雪")
    record = dict.fromkeys(keys, 1) | {"a": {"b": 2}, "branch": [{"": 3}]}
    result = discover_schema([record, {"branch": {"[*]": 4}}])
    paths = {row.path for row in result.schema}
    assert all((key,) in paths for key in keys)
    assert ("a.b",) in paths and ("a", "b") in paths
    assert ("branch", EACH) in paths and ("branch", "[*]") in paths
    assert serialize_path(("branch", EACH, "")) == [
        {"field": "branch"},
        {"each": True},
        {"field": ""},
    ]
    assert display_path(("branch", EACH)) != display_path(("branch", "[*]"))
    assert json_pointer() == ""
    assert json_pointer(("a/b", "a~b", 0, "")) == "/a~1b/a~0b/0/"
    with pytest.raises(ValueError):
        json_pointer((True,))


def test_required_denominator_and_parent_reach() -> None:
    records = [
        {"cards": [{"name": "A"}, {}]},
        {"cards": []},
        {},
        {"cards": [{"name": None}]},
    ]
    result = discover_schema(iter(records))
    rows = {row.path: row for row in result.missingness}
    name = rows["cards", EACH, "name"]
    assert name.accepted_root_records == 4
    assert name.applicable_opportunities == 3
    assert (name.absent_count, name.explicit_null_count, name.non_null_count) == (1, 1, 1)
    assert name.presence_rate == pytest.approx(2 / 3)
    assert name.coverage_rate == pytest.approx(1 / 3)
    assert name.parent_reached_root_records == name.observed_root_records == 2
    assert name.root_reach_rate == 0.5
    assert {
        (branch.ancestor_path, branch.cause, branch.count) for branch in name.blocked_branches
    } == {
        (("cards",), "missing_ancestor", 1),
        (("cards",), "empty_array", 1),
    }
    assert rows["cards", EACH].parent_reached_root_records == 3


def test_expected_paths_with_missing_null_scalar_and_object_branches() -> None:
    target = ("items", EACH, "detail", "code")
    result = discover_schema(
        [
            {},
            {"items": None},
            {"items": True},
            {"items": []},
            {"items": [None, 42, {}, {"detail": {}}, {"detail": None}]},
        ],
        expected_paths=[target, ("unknown", "code"), ("items",)],
    )
    profiles = {row.path: row for row in result.missingness}
    origins = {row.path: row.origin for row in result.schema}
    row = profiles[target]
    assert origins[target] == "expected_only"
    assert origins["items",] == "observed_and_expected"
    assert row.applicable_opportunities == row.absent_count == 1
    assert row.coverage_rate == row.presence_rate == 0
    assert row.parent_reached_root_records == 1 and row.observed_root_records == 0
    assert {(branch.ancestor_path, branch.cause) for branch in row.blocked_branches} == {
        (("items",), "missing_ancestor"),
        (("items",), "null_ancestor"),
        (("items",), "wrong_container"),
        (("items",), "empty_array"),
        (("items", EACH), "null_ancestor"),
        (("items", EACH), "wrong_container"),
        (("items", EACH, "detail"), "missing_ancestor"),
        (("items", EACH, "detail"), "null_ancestor"),
    }
    unknown = profiles["unknown", "code"]
    assert unknown.applicable_opportunities == 0 and unknown.presence_rate is None
    assert unknown.blocked_branches[0].count == 5
    assert ("unknown",) not in profiles


def test_missingness_invariant_holds_for_all_units() -> None:
    result = discover_schema(
        [{"node": [{}, None, [None, {}], {"x": []}]}, [], "scalar"],
        expected_paths=[("node", EACH, "unobserved"), (EACH, "empty")],
    )
    for row in result.missingness:
        assert row.applicable_opportunities == (
            row.absent_count + row.explicit_null_count + row.non_null_count
        )


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ('{"synthetic-private-value":1,"synthetic-private-value":2}', "Duplicate"),
        ('{"synthetic-private-value":', "Invalid JSON"),
        (b'"\xff"', "UTF-8"),
        (b"\xef\xbb\xbf{}", "Invalid JSON"),
        ("NaN", "Non-finite"),
        ("Infinity", "Non-finite"),
        ("-Infinity", "Non-finite"),
        ("1e9999", "Non-finite"),
        ("-1e9999", "Non-finite"),
        ("[" * 2000 + "]" * 2000, "nesting"),
    ],
)
def test_strict_loader_rejects_bad_json_without_sensitive_values(
    data: str | bytes,
    message: str,
) -> None:
    with pytest.raises(StrictJsonError, match=message) as error:
        strict_json_loads(data)
    assert "synthetic-private-value" not in str(error.value)


def test_strict_loader_byte_limit_and_valid_input() -> None:
    assert strict_json_loads(b'{"code":"001"}') == {"code": "001"}
    assert strict_json_loads('"雪"', max_bytes=5) == "雪"
    with pytest.raises(StrictJsonError, match="max_bytes"):
        strict_json_loads('"雪"', max_bytes=4)
    with pytest.raises(ValueError, match="positive integer"):
        strict_json_loads("[]", max_bytes=False)
    assert strict_json_loads(json.dumps(['[{}]"\\']), max_nesting=1) == ['[{}]"\\']
    with pytest.raises(StrictJsonError, match="max_nesting"):
        strict_json_loads("[[]]", max_nesting=1)


@pytest.mark.parametrize("value", [(1,), {1: "x"}, object(), float("nan"), float("inf")])
def test_rejects_unsupported_parsed_values(value: object) -> None:
    with pytest.raises(InvalidJsonRecord):
        discover_schema([{"nested": value}])


def test_cycles_are_rejected_but_shared_references_are_valid() -> None:
    cyclic = []
    cyclic.append({"self": cyclic})
    with pytest.raises(InvalidJsonRecord, match="Cyclic"):
        discover_schema([cyclic])
    shared = {"field": 1}
    assert discover_schema([[shared, shared]]).visited_nodes == 5


@pytest.mark.parametrize(
    ("limits", "name", "attempted", "nodes", "roots"),
    [
        (DiscoveryLimits(max_depth=1), "max_depth", 2, 2, 1),
        (DiscoveryLimits(max_paths=1), "max_paths", 2, 1, 1),
        (DiscoveryLimits(max_records=1), "max_records", 2, 4, 1),
        (DiscoveryLimits(max_nodes=1), "max_nodes", 2, 1, 1),
    ],
)
def test_limits_report_partial_without_false_missingness(
    limits: DiscoveryLimits,
    name: str,
    attempted: int,
    nodes: int,
    roots: int,
) -> None:
    records = [{"a": {"b": 1}, "c": 2}, {"d": None}]
    result = discover_schema(iter(records), limits=limits)
    assert not result.complete and result.limit_event is not None
    assert (result.limit_event.name, result.limit_event.attempted_count) == (name, attempted)
    assert result.limit_event.configured_limit == 1
    assert result.visited_nodes == nodes and result.accepted_root_records == roots
    assert all(not row.complete for row in result.schema)
    for row in result.missingness:
        assert row.applicable_opportunities is None and row.absent_count is None
        assert row.coverage_rate is None and row.root_reach_rate is None
        assert row.blocked_branches == ()


def test_exact_limits_complete_and_expected_paths_count_toward_caps() -> None:
    result = discover_schema([{}], limits=DiscoveryLimits(0, 1, 1, 1))
    assert result.complete and result.visited_nodes == 1
    result = discover_schema([], expected_paths=[("a", "b")], limits=DiscoveryLimits(max_paths=2))
    assert not result.complete and result.visited_nodes == 0
    assert result.limit_event is not None and result.limit_event.name == "max_paths"
    with pytest.raises(ValueError, match="nonnegative integer"):
        DiscoveryLimits(max_depth=-1)
    with pytest.raises(ValueError, match="EACH"):
        discover_schema([], expected_paths=[("invalid", 3)])


def test_deep_input_is_iterative_when_depth_limit_is_raised() -> None:
    value: object = None
    for _ in range(1100):
        value = [value]
    result = discover_schema([value], limits=DiscoveryLimits(max_depth=1100))
    assert result.complete and result.visited_nodes == 1101


def test_counts_order_and_shape_fingerprint_are_deterministic() -> None:
    a = {"labels": ["X"], "id": 1}
    b = {"id": 2, "labels": ["Y", "X"]}
    first = discover_schema([a, b], expected_paths=[("optional",), ("id",)])
    reordered = discover_schema(
        [b, dict(reversed(list(a.items())))],
        expected_paths=[("id",), ("optional",)],
    )
    assert json.dumps(first.to_dict(), allow_nan=False) == json.dumps(reordered.to_dict())
    assert (
        first.shape_fingerprint
        == discover_schema(
            [a],
            expected_paths=[("optional",), ("id",)],
        ).shape_fingerprint
    )
    assert (
        first.shape_fingerprint
        != discover_schema(
            [{"labels": [], "id": 1}],
            expected_paths=[("optional",), ("id",)],
        ).shape_fingerprint
    )
    complete = discover_schema([a])
    partial = discover_schema([a, a], limits=DiscoveryLimits(max_records=1))
    assert complete.shape_fingerprint != partial.shape_fingerprint


def test_unrelated_domains_stream_once_without_exporting_scalar_values() -> None:
    def roots() -> Iterator[InputRecord]:
        yield InputRecord(
            {"event": {"entries": [{"rank": 1, "alias": "synthetic-private-user"}]}},
            provenance="private-provenance",
        )
        yield InputRecord({"inventory": [{"sku": "0003", "quantity": 4.5}]})

    result = discover_schema(roots())
    paths = {row.path: dict(row.type_histogram) for row in result.schema}
    assert paths["event", "entries", EACH, "rank"] == {"integer": 1}
    assert paths["inventory", EACH, "sku"] == {"string": 1}
    assert paths["inventory", EACH, "quantity"] == {"number": 1}
    payload = json.dumps(result.to_dict(), allow_nan=False)
    assert all(
        secret not in payload for secret in ("synthetic-private-user", "0003", "private-provenance")
    )
    assert "may contain sensitive" in payload
