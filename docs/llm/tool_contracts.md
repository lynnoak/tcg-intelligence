# Phase 2.1.2 · Explicit scope

The tool name and typed arguments form the plan. V3 adoption uses window, metric, optional set_code and collector_number, and either series or top. Growth and ML retain V2 inputs. Python separately derives constraints from the question and requires equality with strict V2 filters. Unknown scope can require clarification before inference.

- Use exact fiction-2 codes and printing strings including zeros. Double-quoted exact Fable labels resolve only to unique recorded printings using the synthetic generator convention. No fuzzy matching or equivalence across printings.
- Set metrics cover penetration rate, usage share and top 5 concentration. Card metrics cover inclusion rate, total copies and mean copies per including deck. Rank top 1–20 sets or printings, optionally within one set for printing rankings. Series allow up to 20 aligned buckets.
- UTC dates use [start,end). A bare ISO day means one day. Use a Monday with “week of”, ISO YYYY-Www, an explicit start to exclusive end, YYYY-MM or an English month and year. Latest available week and latest available complete month use the fiction-2 boundary of April 6, 2026. A calendar month is a total unless series is requested. Weekly March starts run March 2 through March 30, ending April 6 exclusive.
- Compare two week or month starts for set usage-share growth with five contributors and residual. Specify a Monday for frozen forecasts or anomaly context. Median / MAD is the default, with Isolation Forest available.
- Explicit French output follows “en français” or “in French”. French input recognition is limited. Unsupported examples include market questions, multi-tool analysis, arbitrary relative dates and ambiguous names. Rules check recognized constraints only. Other wording can be missed or rejected.

Each rejection retains the attempt. A single optional repair includes the question, rejected call, error and required normalized filters. This gives the model deterministic guidance. No retries follow analytical execution. Evidence checks cover identity, units, filters, bucket boundaries, coverage count, ranking membership and order, comparison starts and ML weeks. A missing bucket blocks presentation. Explicit null observations remain visible with availability status. An absent forecast target can only return unavailable evidence.

# Phase 2.1.2a · Presentation and interpretation

The [supervised workflow](../../src/tcg_intelligence/llm/supervised.py) keeps legacy status and final fields for the frozen evaluators. A new [presentation](../../src/tcg_intelligence/llm/presentation.py) independently preserves ordered facts, filters, coverage, provenance, source limitations, metric definitions, units and typed details. Display lines use source units and half-open UTC dates. Rounded signed changes are for reading only. Machine-readable numerical evidence retains full precision.

| outcome field | Meaning |
|---|---|
| request | validated, rejected or no_tool |
| execution | succeeded, failed or not_run |
| availability | Source status including unavailable, undefined, partial and monitoring states. Null before evidence exists |
| presentation | rendered, failed or not_run |
| scope | Independent agreement with expected request, null for unassessed interactive questions |
| interpretation | not_requested, validated, invalid, missing or unavailable |
| success | Historical evaluator decision when scored. Null when unassessed |

`evidence_only` means a view exists without a requested interpretation. A second-pass failure may retain a legacy unsupported_answer or runtime_error status alongside successful execution and presentation. Only validated interpretations are exposed in the separate interpretation field. Diagnostics retain the reason. Never infer scope from a valid citation or successful presentation.

The single-question anomaly adapter uses MonitorResult, a strict Result extension carrying the verified threshold when present. Archived V2 records and frozen evaluations keep their existing contracts. Missing thresholds render as null. No threshold is inferred from a score.

# Phase 2.1.1 · Model-facing version 3.0

[V3 Pydantic definitions](../../src/tcg_intelligence/llm/simplified.py) generate the [snapshot](../../configs/llm/v3_schemas.json). The original [V2 snapshot](../../configs/llm/analytics_schemas.json) and strict execution contracts remain authoritative. V3 changes only set and card adoption. Growth, anomaly and forecast already take explicit analytical identifiers and period starts without redundant aggregation decisions.

| V3 adoption input | Deterministic V2 mapping |
|---|---|
| window as YYYY-MM-DD | Require Monday and add seven days for the exclusive end |
| window as latest_week | Resolve the last complete fiction-2 week from its verified exclusive cutoff, March 30 through April 6 exclusive |
| window as YYYY-MM-DD/YYYY-MM-DD | Use the exact half-open UTC interval |
| Neither series nor top | single_entity and total |
| series as week or month | time_series and the supplied granularity |
| Integer top from 1 to 20 | ranking over the entire interval, total, preserve top |
| metric, set_code, collector_number | Exact passthrough with existing V2 validation |

Neither the clock nor model-selected storage determines relative dates. This mapping is specific to the verified fiction-2 cutoff. Reject unsupported windows, mixed ranking and series, unaligned boundaries, preselected ranked entities, missing single-entity identifiers, coercions and unknown keys. Existing V2 mode and period fields are invalid in V3. V2 enforces coverage and scope at execution. The study also checks explicit weekly intent and rank size before dispatch. Unsupported or ambiguous requests are never retried. See [offline tests](../../tests/test_llm_ablation.py).

# Phase 2.1 contracts · 2.0

[analytics.py](../../src/tcg_intelligence/llm/analytics.py) defines Pydantic contracts, KPI mapping and deterministic adapters. The same Tool registry class and schema projection used for the 1.0 benchmark serve both interfaces. Production definitions bind only a verified session. The [generated snapshot](../../configs/llm/analytics_schemas.json) contains the five function definitions and shared typed result. Cross-field validators remain authoritative even when a provider omits keywords.

## Shared inputs and access rules

- Read-only local synthetic data only. No model argument can select a source, operation outside the allowlist, path, database, network address or program. The application checks Docker ownership, acquisition, batch, generator and artifact hashes. No ML training occurs.
- For adoption require metric, start and end. Use ISO dates within 2026-01-05 through 2026-04-06, UTC, end exclusive. Use exact case-sensitive set codes F00 through F11 and exact recorded collector strings. Nonempty identifiers allow Unicode up to 64 characters without whitespace. Unknown entities fail closed.
- The default single_entity mode requires a set and, for cards, a collector number. Ranking uses the same total window, top 5 by default, integer 1–20. A set ranking forbids a set filter. Card ranking can restrict the set and forbids a printing filter. Both modes require period total. The time_series mode requires one entity and period week or month with complete Monday or month-start boundaries. Limit 20 rows. Keep top at its default outside rankings.
- Model arguments cannot override the trusted context. Strict contracts reject extra keys, wrong types, reversed intervals and incompatible modes. Explicit dates, set codes, printing strings, rank limits and common metric phrases receive additional checks. Ambiguity should produce clarification. Wording checks cannot establish general semantic equivalence.
- The private snapshot projector can consume an already authorized research snapshot in deterministic tests. It checks origin and policy. It grants no database access. The live CLI never loads private data. Public and commercial paths remain closed.

## Evidence and supervision

Each Result records tool/version, execution ID, dataset/acquisition/batch, filters, metric name and ID, unit, status, coverage and bounded rows. Rates are fractions. Coverage includes events, eligible decks and available coverage ratios. Adoption rows retain counts and denominator where defined. Preserve nulls, missing coverage, undefined metrics and unavailable predictions. ML details include the evaluation digest. See [production examples](tool_catalog.md).

[supervised.py](../../src/tcg_intelligence/llm/supervised.py) permits one native call and one structured response. Both providers use loopback with environment proxies and redirects disabled. The CLI disables tracing. Never dispatch free-form text. Reject unknown, malformed or multiple calls. Fail without inference retries. Status values include invalid_request, execution_error, runtime_error, unsupported_answer, unsupported, clarify and validated.

The model receives compact evidence with an execution-specific reference. The second response must match this reference, first start date, metric, unit, first value rounded to six decimal places and interpretation category. The application renders all exact facts, limitations and the full execution ID from validated evidence. The model never supplies free-form conclusions. This verifies a narrow structured interpretation. It cannot prove the user's intended cohort or independent understanding of every row. English labels are the default. Explicit French requests receive French labels and caveats while structured identifiers remain unchanged.

Tests cover [deterministic adapters](../../tests/test_llm_analytics.py) and [provider and evidence checks](../../tests/test_llm_supervised.py).

# Contract and execution rules

[Strict Pydantic classes](../../src/tcg_intelligence/llm/contracts.py) define inputs and outputs. The [registry](../../src/tcg_intelligence/llm/registry.py) binds stable names to versions, restrictions, metrics and [fictional implementations](../../src/tcg_intelligence/llm/benchmark_tools.py). The [generated snapshot](../../configs/llm/tool_schemas.json) includes full input and output contracts and the tool definitions supplied to the SDK. It is generated evidence, never a second source of truth.

The SDK can omit schema keywords. The projection describes bounds and defaults in property descriptions and presents the optional collector as an omittable string. Pydantic checks extra keys, strict types, enums and cross-field rules regardless of model output.

## Shared rules for all three mocks

- Require exact string `set_code` in NOVA or ÉON. Only NOVA 007, NOVA 012 and ÉON 001 exist. Never coerce collector numbers.
- Weeks begin on UTC Mondays. Use ISO strings. Valid starts are 2026-01-05, 2026-01-12 and 2026-01-19. Exclusive ends are 2026-01-12, 2026-01-19 and 2026-01-26. Boundaries must increase. The reference date is 2026-01-26.
- Adoption requires a string metric from the relevant [catalog entry](tool_catalog.md). Optional start and end default to 2026-01-12 and 2026-01-19. Optional period is week by default or total. Reject totals mixing observed and missing weeks. Growth requires two ordered week starts.
- Source fictional-v1 has 100 eligible decks and 1,000 known-set copies per observed week. The week of January 19 is missing. Filter entities without changing denominators. Missing values are null with missing status. A measured zero is available.
- Adoption returns source, set_code, metric, unit and rows with start, collector_number, numerator, denominator, value and status. Copies have no denominator. Percent values are already multiplied by 100. Growth returns source, set, weeks, status, ordered denominators, signed change, printing contributions and residual in percentage points. Missing growth has null change and residual and an empty contribution map.
- Only a single allowlisted native call can run. Unknown names, multiple calls, validation failures and second requests stop execution. Mock or output failures raise an execution error. Free text is never dispatched. No database or shell arguments, arbitrary code, writes or external access are available to tools.
- Keep fixture ID and normalized request together with results. A future adapter must bind an approved source internally and retain provider, game, batch, coverage and observation evidence per [analytics contracts](../architecture/ai_tool_contracts.md). Fixture enums and observation bounds need a reviewed production replacement.

All three tools share [contract tests](../../tests/test_llm_contracts.py), [registry and snapshot tests](../../tests/test_llm_registry.py) and [mocked lifecycle tests](../../tests/test_llm_benchmark.py).

## V4 entity selection

V4 extends V3 flat fields. Resolve set_code and expansion_name consistently. Card requests accept card_name with optional set and collector filters or a full printing identifier. Ranking forbids a selected printing. Preserve the observed (game, set_code, collector_number) tuple and leading zeros. Compare names using NFC, case folding and collapsed whitespace, preserving punctuation and suffixes. Quote single ordinary words. Unquoted multiword labels require complete boundaries and one longest unambiguous match.

Selection defaults to exact. Multiple matches require clarification. Explicit clarify lists candidates. Explicit all or compare requests produce one to five sequential V2 card requests. Above five, require filtering. Latest uses expansion release dates as a proxy only with full coverage and one latest match. No popularity or collector ordering breaks ties. The universe contains observed printings only.

One model request and at most one repair must agree with the independently derived plan. Preserve metric, window, grain and cohort. Validate all requests before execution and verify each output separately. Retain failures and unavailable observations separately. Never sum inclusion rates. Optional checked interpretation applies to single results only. V2 and V3 remain available.
