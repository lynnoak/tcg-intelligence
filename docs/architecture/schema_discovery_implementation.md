# Generic JSON schema discovery implementation

Phase 0.2.2b.1 implements offline discovery and conditional missingness. The existing acquisition script and source outputs retain their own behavior. [Design](data_profiling_design.md) · [Output contracts](profiling_output_contracts.md)

## API and module responsibilities

Import from `tcg_intelligence.profiling`. `schema.py` owns traversal, immutable `DiscoveryLimits`, optional `InputRecord` wrappers, and per-path accumulators. `paths.py` owns typed paths and concrete pointers. `parsing.py` supplies the optional strict decoder. `reports.py` supplies immutable result, schema, collection, missingness, blocked-branch and limit-event models.

```python
from tcg_intelligence.profiling import EACH, discover_schema, json_pointer, strict_json_loads

document = strict_json_loads(b'[{"items":[{"code":"001"}]},{"items":[]}]')
result = discover_schema(iter(document), expected_paths=[("items", EACH, "code")])
payload = result.to_dict()
pointer = json_pointer(("items", 0, "part/number~raw"))
assert pointer == "/items/0/part~1number~0raw"

one_root = discover_schema([document])
assert one_root.accepted_root_records == 1
assert result.accepted_root_records == 2
```

Record boundaries are caller-selected. A document array can enter as one root or each element can enter as its own root. Object, array, string, integer, number, boolean and null roots can coexist. An `InputRecord(value, provenance=...)` carries opaque context through the call interface. Provenance is neither interpreted nor retained in aggregate results, and caller-defined identifiers do not affect root counting. The iterable is consumed once and roots are not buffered.

## Observed structure and missingness

A path is an immutable tuple of exact key strings and the `EACH` token. Root is `()`, serialized as `[]`. `("items", EACH, "part/number")` serializes as `[{"field":"items"},{"each":true},{"field":"part/number"}]`. A literal `"[*]"` key serializes as a field. Display paths quote object keys and are for inspection. JSON Pointers use concrete indexes and escape tilde and slash. The root pointer is the empty string.

Type inference uses parsed Python types directly. Boolean, integer and floating-point number remain distinct. No date, timestamp or numeric-string coercions occur. Lists and dictionaries contribute independent container summaries with count, empty count, minimum, maximum and total sizes. This phase omits collection-size histograms. Unsupported values, non-string dictionary keys and cycles met during traversal raise `InvalidJsonRecord`. Shared acyclic references count as distinct occurrences when reached through separate branches.

At a direct object member, applicable opportunities equal the count of reached object parents. Absent = opportunities − observed occurrences. Observed occurrences partition into explicit null and non-null. Presence is (null + non-null) / opportunities. Coverage is non-null / opportunities. At an array item, opportunities equal the total actual elements and absent is zero. At the root, each accepted record is one opportunity. Ratios with zero denominators are null. A present empty container contributes a non-null observation. An empty array yields zero element opportunities; an empty object yields one opportunity for each known direct member.

Root reach is the number of roots with at least one parent of the required container kind divided by the accepted root count. Empty containers count as reached parents even where they offer zero elements. For the root path itself, each completely traversed input root is counted once. A separate observed-root count tracks roots with at least one value at the target, including an explicit null. Repeated matches in a root add occurrences while adding at most one to either root count.

Blocked branches count first failed traversal opportunities by ancestor path and cause for a target path. Missing ancestors, null ancestors, wrong container types and empty arrays are separate. A missing target member counts as absent; it becomes a missing ancestor only for a descendant. Descendant reports inherit earlier failures, so counts across depths or targets cannot be treated as unique roots. Explicit expected paths are emitted even when never observed. Their implicit prefixes support denominator and blocked-branch calculations. An implicit prefix is emitted only when observed or explicitly expected.

## Limits and strict parsing

| Discovery ceiling | Default | Counting rule |
| --- | ---: | --- |
| `max_depth` | 32 | Root depth zero. Each key or element step adds one. Expected paths count as well. |
| `max_paths` | 10,000 | Distinct normalized accumulator paths, including root when encountered and implicit expected prefixes. |
| `max_records` | 100,000 | Admitted input positions. The engine requests one extra record only to detect overflow. A root admitted before a traversal cutoff is included in this counter. |
| `max_nodes` | 5,000,000 | Successfully visited values, including roots, containers and every actual element or member value. Expected paths alone add zero nodes. |

All ceilings accept nonnegative integers. The first attempted breach stops the run, reports the ceiling and attempted count or depth, and marks all rows partial. Partial histograms, size observations and root counts describe the visited prefix. Opportunities, absence counts, all rates and blocked-branch diagnostics are suppressed because that prefix can end inside a container. Traversal uses an explicit stack and retains structural accumulators plus current ancestors. Partial results may depend on input iteration order, including object member order, because a different traversal can reach a different prefix before the limit. Complete results with equivalent input evidence are order-independent.

`strict_json_loads` accepts bytes or text and uses UTF-8 without a BOM. Defaults are 16 MiB of UTF-8 data and 128 open containers. The nesting preflight ignores quoted content and escaped quotes. The standard library decoder validates syntax, and the loader rejects duplicate keys, non-finite constants, float overflow, invalid encoding and interpreter parser-limit failures using `StrictJsonError`. Invalid syntax errors expose line and column only. Duplicate-key evidence is available at parse time and cannot be recovered from a dictionary that already collapsed duplicates. Integers are exact within the interpreter's digit guard. Floats use Python binary64 precision, so decimal rounding and underflow can occur. Tokens such as `1.0` and `1e0` retain the number type. Discovery limits also apply when callers use already-parsed input independently of this utility.

## Serialization and fingerprint

`DiscoveryResult.to_dict()` yields JSON-compatible schema and missingness row lists, with contract version `schema-discovery/1.0`. It includes discovery counters, completeness and a limit event when applicable. It does not construct the future run/source metadata envelope. The shape fingerprint is SHA-256 over compact ASCII JSON of an ordered array containing the contract version, completeness, then rows of serialized path, origin and ordered observed type names. Paths sort by prefix with fields ordered lexically before wildcard siblings. Type names have fixed order: null, boolean, integer, number, string, object, array. The hash excludes counts, values, timestamps, run IDs and provenance. Container cardinalities and null/missing rates are separate statistical evidence. Complete and truncated shapes hash differently. Equivalent shape does not establish semantic identity.

Outputs contain no observed scalar values or input records. Exact paths can still expose sensitive dynamic keys. Keep reports local by default and review keys and aggregate disclosures before sharing.

## Reproducible synthetic experiment

From the repository root, run the following in the existing Python environment, for example via `uv run --offline python -`. Each size is measured once without tracing for elapsed time, then again with tracing for peak allocation. It uses a fixed eight-path structure and a generator.

```python
from time import perf_counter
from tracemalloc import get_traced_memory, start, stop

from tcg_intelligence.profiling import discover_schema


def records(n):
    for i in range(n):
        yield {
            "warehouse": {"region": "test", "active": True},
            "inventory": [
                {"sku": "0001", "quantity": i},
                {"sku": "0002", "quantity": None},
            ],
        }


for n in (1000, 10000, 100000):
    begin = perf_counter()
    result = discover_schema(records(n))
    elapsed = perf_counter() - begin
    start()
    traced = discover_schema(records(n))
    _, peak = get_traced_memory()
    stop()
    assert result.to_dict() == traced.to_dict()
    print(n, result.visited_nodes, len(result.schema), elapsed, result.limit_event, peak)
```

Observed locally on Windows with Python 3.12.16:

| Roots | Visited nodes | Paths | Elapsed | Peak traced Python allocation | Limit event |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1,000 | 11,000 | 8 | 0.0118 s | 9,864 bytes | None |
| 10,000 | 110,000 | 8 | 0.1149 s | 9,152 bytes | None |
| 100,000 | 1,100,000 | 8 | 1.2038 s | 9,136 bytes | None |

Traced allocation excludes total process memory and the separate serialization step. This fixed-shape experiment establishes neither high-cardinality behavior nor production scalability. Memory can grow with distinct paths, ancestor diagnostics, input document size and configured depth. Lower ceilings are appropriate for inputs with wide or unstable keys. There is no persisted report writer. Scalar distributions, cardinality, relationships, keys, joins, source adapters, domain rules, KPI evaluation and schema drift comparison remain future phases.

