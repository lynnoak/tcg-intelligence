# Generic statistical profiling implementation

Phase 0.2.2b.2 extends the offline Python API with scalar statistics, cardinality, duplicate diagnostics, candidate keys and explicit relationship evaluation. The [schema discovery API](schema_discovery_implementation.md) keeps its existing behavior and result contract. [Output contracts](profiling_output_contracts.md)

## API and implementation

```python
from tcg_intelligence.profiling import (
    EACH,
    ProfilingLimits,
    RelationshipSpec,
    discover_candidate_keys,
    evaluate_relationship,
    evaluate_relationships,
    profile_fields,
)

fields = profile_fields(
    iter([{"items": [{"quantity": 0}, {"quantity": 4}]}]),
    expected_paths=[("items", EACH, "quantity")],
    limits=ProfilingLimits(max_numeric_per_type=100),
)
keys = discover_candidate_keys(
    ({"site": site, "slot": slot} for site in ("A", "B") for slot in (1, 2)),
    collection_id="inventory",
    candidate_fields=[("site",), ("slot",)],
)
join = (
    evaluate_relationship(
        [{"id": "A"}, {"id": "B"}],
        [{"site": "A"}, {"site": "A"}],
        parent_fields=(("id",),),
        child_fields=(("site",),),
    )
    .relationships[0]
    .join
)
assert join.observed_cardinality == "one_to_many"
```

- `schema.py` supplies the existing typed-path walker, validation and structural limits. Private callbacks receive each visited value or each fully traversed root. Discovery and scalar aggregates share one traversal.
- `equality.py` tags scalars by native type and supplies bounded frequency tracking, payload accounting and `ProfilingLimits`.
- `statistics.py` builds path-level aggregates alongside the discovery output. `keys.py` evaluates explicit paths at logical-record grain. `relationships.py` compares frequency indexes and calculates join expansion without creating joined records.
- `evaluate_relationships` takes an iterable of ordered `RelationshipSpec` mappings, with an explicit input collection per side. The single-mapping helper returns the same batch type. Inputs are consumed once per collection. A caller that wants to use a one-shot iterator for both sides must provide separate iterators.

## Grains and equality

Scalar statistics count repeated array elements at normalized paths. Missingness and null counts remain in the embedded schema report. Object and array occurrences are represented there, while the scalar cardinality denominator includes only non-null scalar values. An expected-only field has no type statistics and a zero distinct count when traversal completes.

Key and relationship analyses use one supplied root as one logical record. Exact nested field paths can select single scalar members. An empty path selects a scalar root. Wildcard paths are reported as unsupported because their array grain may produce multiple values. No flattening or Cartesian expansion occurs. The record walker validates the traversed structure before classifying key components. Composite key states are disjoint, with precedence invalid, missing, null, then usable. An absent component or ancestor is missing, a null value or ancestor is null, and an incompatible container or non-scalar terminal value is invalid. All validated records, including repeated records, contribute to the record denominator.

Typed equality tags boolean, integer, number and string separately. `true`, `1`, `1.0`, `"1"` and `"001"` differ. Positive and negative floating-point zero compare equal to each other within the number type. Strings compare by exact, case-sensitive code point sequence. There is no trimming, Unicode normalization, numeric parsing, or semantic identity inference. Null and missing are separate states and both are excluded from key matching. Invalid parsed Python values follow the schema engine error policy.

## Statistical and duplicate definitions

Numeric groups report counts, sign counts, extrema, mean, population variance and population standard deviation. Integers and numbers are evaluated separately. Incremental sums and sums of squares use integer or exact rational arithmetic over parsed values to avoid cancellation and overflow in the intermediate moments. Population variance is `sum(x*x)/n - (sum(x)/n)^2`. A singleton has zero variance and standard deviation. With zero observations, the group is absent. Finite representable results are converted at the report boundary. Exact integral results on integer paths remain integers up to 2,048 bits to stay below the interpreter's configurable decimal-output guard. Large fractional integer statistics above the binary64 integer-resolution range are unavailable. Floating-point results may round. Overflow or nonzero underflow is reported as unavailable. Standard deviation is computed from the exact variance using a 40-digit decimal intermediate, so a representable deviation may be reported even when its variance is unavailable.

Exact full-retention quartiles use linear interpolation at index `(n - 1) * p` for `p` of 0.25, 0.5 and 0.75. The retained count and method are explicit. Once retention fails for a group, quantiles are unavailable, with no sampled estimates. Independent numeric moments and signs continue if supported.

String lengths count Python Unicode code points. Empty and whitespace-only counts are disjoint. Whitespace-only uses Python's Unicode `isspace()`. Boolean ratios divide true or false counts by observed booleans. Ratios with zero denominators are null.

Exact cardinality reports distinct values, uniqueness (distinct / valid non-null observations) and duplicate excess (valid non-null observations − distinct). A duplicate group has frequency greater than one. The number of observations in duplicate groups sums the full frequencies of those groups. For keys, the same diagnostics count typed tuples among usable records. Exact logical-record deduplication is deferred. This avoids introducing a separate recursive equality, ordering and hashing policy in this phase.

## Candidate status and join measures

A key is an `observed_unique_candidate` only with at least one record, valid non-null keys on all records, distinct keys for every record, and complete evaluation. Other outcomes identify incomplete, non-unique, unsupported, empty or truncated evidence. Singletons can qualify but provide weak evidence. Caller-supplied field sets yield sorted single fields and bounded pairs. Relationship mappings are explicit and preserve caller mapping and component order. Duplicate field mappings on one side share a frequency index. Collection IDs are caller labels. Use safe labels and scope records appropriately before comparing cross-provider keys.

Relationships are reported **parent to child**. Distinct inclusion is shared distinct keys / distinct usable child keys. Jaccard uses the distinct union. Valid-key coverage is matched child rows / usable child rows. Overall coverage divides by all child rows. The parent-side mirrors use the corresponding parent counts. Orphans are unmatched **usable** child rows, excluding missing, null and invalid keys. Inner join rows sum `parent_frequency * child_frequency` over shared tuples. Average fan-out divides that sum by matched child records. Maximum fan-out takes the largest parent multiplicity among shared keys, and ambiguous child rows count rows with more than one parent match.

| Required synthetic fixture | Observed |
| --- | ---: |
| Parent records / distinct keys / duplicate excess | 4 / 3 / 1 |
| Child records / usable keys / distinct keys | 6 / 4 / 3 |
| Child missing / explicit null | 1 / 1 |
| Shared distinct / distinct inclusion | 2 / 2⁄3 |
| Matched / orphan child rows | 3 / 1 |
| Valid-key / overall child coverage | 3⁄4 / 3⁄6 |
| Inner join rows / maximum parent matches | 4 / 2 |
| Observed matched-key cardinality | Many-to-many |

Cardinality is classified from maximum parent and child multiplicities **among shared keys**. Parent maximum one and child maximum above one is one-to-many. Multiplicity on each side can occur on different shared keys. Evidence is insufficient when either side has no usable keys, and no observed overlap means both sides have usable keys but none match. Side-level uniqueness still uses the entire usable side. No report verifies a business constraint.

## Resource protection, determinism and privacy

| Limit | Default | Scope |
| --- | ---: | --- |
| `max_depth`, `max_paths`, `max_records`, `max_nodes` | 32 / 10,000 / 100,000 / 5,000,000 | Each structural traversal, including each relationship side. |
| `max_distinct_per_field` | 10,000 | Per path across scalar types, or per candidate or side key index. |
| `max_distinct_total` | 250,000 | Shared retained distinct entries per call, across paths or logical key indexes and both join sides. |
| `max_numeric_per_type`, `max_numeric_total` | 10,000 / 100,000 | Retained observations per path and numeric type, and total per call. |
| `max_scalar_bytes`, `max_retained_bytes` | 16 KiB / 32 MiB | Per scalar and shared value payload budget across retained frequency entries and numeric observations. |
| `max_candidate_fields` | 20 | Supplied path entries scanned per search, including duplicates. |
| `max_composite_width`, `max_composite_combinations` | 2 / 200 | Candidate width and number of pairs evaluated per search. |
| `max_relationships` | 100 | Explicit relationship evaluations per batch. |

Payload weights charge four bytes per string code point, magnitude bytes for integers with a minimum of one, and eight bytes for floats and booleans. A distinct retained tuple is charged once per index for all its components. A retained numeric sample is charged separately. The cap excludes object, hash index, path and arithmetic overhead and memory already owned by the caller. Per-scalar limits also protect numeric moment calculation. Frequency bounds are not total process-memory limits.

After a cardinality cutoff, the retained distinct count is a valid lower bound, and uniqueness and exact duplicate metrics are unavailable. Other type groups and independent length, sign and moment statistics may remain complete. After a structural cutoff, field counts describe a visited prefix, and inherited missingness, exact cardinality and numeric summary statistics are suppressed. Any string length statistics and boolean counts in partial output describe the visited prefix. Key totals count fully traversed roots only. A retention-only cutoff leaves key component counts and completeness ratios intact. A traversal cutoff suppresses key completeness ratios. Joins are unavailable when either index is incomplete, so an unindexed key cannot become a false orphan. Candidate search cutoffs report the first excluded position and preserve evaluated candidates. Complete results are deterministic for equivalent input evidence and the same mapping order. Partial evidence can depend on traversal order.

The versioned `statistical-profiling/1.0` payloads are in-memory reports without the future run/source lineage envelope or JSONL writer. No raw string categories, key tuples, duplicate records or unmatched key values are exported. Exact paths, caller labels, numeric extrema, quantiles and small aggregates can reveal information. Hashing identifiers alone does not anonymize them. Review before sharing the reports.

## Synthetic performance experiment

Run this script from the repository root with the existing environment, for example via `uv run --offline python -`. The timer pass excludes tracing. A second pass measures peak traced Python allocations and checks result equality. Joins are counted, never materialized.

```python
from time import perf_counter
from tracemalloc import get_traced_memory, start, stop

from tcg_intelligence.profiling import (
    discover_candidate_keys,
    evaluate_relationship,
    profile_fields,
)


def low():
    return profile_fields(
        {"segment": ("A", "B", "C")[i % 3], "active": i % 2 == 0} for i in range(100_000)
    )


def high():
    return profile_fields({"value": i} for i in range(20_000))


def keys():
    return discover_candidate_keys(
        ({"site": i // 100, "slot": i % 100, "category": str(i % 4)} for i in range(10_000)),
        candidate_fields=[("site",), ("slot",), ("category",)],
    )


def join(parent_count, child_count, repeated):
    return evaluate_relationship(
        ({"key": 0 if repeated else i} for i in range(parent_count)),
        ({"key": 0 if repeated else i % parent_count} for i in range(child_count)),
        parent_fields=(("key",),),
        child_fields=(("key",),),
    )


for label, run in (
    ("low", low),
    ("high", high),
    ("keys", keys),
    ("unique-parent", lambda: join(1_000, 10_000, False)),
    ("duplicate-parent", lambda: join(1_000, 10_000, True)),
):
    begin = perf_counter()
    result = run()
    elapsed = perf_counter() - begin
    start()
    traced = run()
    _, peak = get_traced_memory()
    stop()
    assert result.to_dict() == traced.to_dict()
    print(label, round(elapsed, 4), peak, result.complete)
    if label in {"low", "high"}:
        for field in result.fields:
            if field.types:
                print(
                    field.path,
                    field.cardinality.exact_distinct_count,
                    field.cardinality.distinct_count_lower_bound,
                    field.cardinality.limits,
                    getattr(field.types[0].summary, "limits", ()),
                )
    elif label == "keys":
        print(
            len(result.candidates),
            [c.evidence.cardinality.exact_distinct_count for c in result.candidates],
        )
    else:
        row = result.relationships[0]
        print(
            len(result.relationships),
            row.parent.cardinality.exact_distinct_count,
            row.child.cardinality.exact_distinct_count,
            row.join.expected_inner_join_rows,
        )
```

Observed on Windows with Python 3.12.16:

| Case | Input records | Scalar fields / candidate evaluations / relationships | Distinct evidence | Elapsed | Peak traced Python allocation |
| --- | ---: | --- | --- | ---: | ---: |
| Low cardinality | 100,000 | 2 / 0 / 0 | Exact 2 and 3 | 0.4974 s | 6,727 bytes |
| High cardinality | 20,000 | 1 / 0 / 0 | Lower bound 10,000 | 0.1002 s | 1,639,679 bytes |
| Multiple keys | 10,000 | 0 / 6 / 0 | Exact 4, 100, 100, 400, 100, 10,000 | 0.1396 s | 1,994,761 bytes |
| Unique parent | 1,000 + 10,000 | 0 / 0 / 1 | Exact 1,000 per side | 0.0514 s | 133,948 bytes |
| Duplicate parent | 1,000 + 10,000 | 0 / 0 / 1 | One exact key per side | 0.0472 s | 4,734 bytes |

Only the high-cardinality workload triggered limits. The per-path distinct and numeric-group retention caps were both exceeded at attempt 10,001. Moments continued. The unique-parent workload implied 10,000 joined rows and the duplicate-parent workload implied 10,000,000. Traced Python allocation is neither total process memory nor a production capacity estimate. Distinct paths, retained indexes, numeric magnitude, concurrency and caller input size can all change resource use.

Phase 0.2.2b.3 should introduce the Limitless adapter and establish explicit tournament, standing, and deck-entry boundaries with lineage, then add Pokémon-specific checks separately. Keep KPI evaluation, drift comparison, production reporting, and normalized storage in their own phases.

