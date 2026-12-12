# Architectural decisions

## Python 3.12, uv, and src layout

Use Python 3.12 and uv with a lockfile and an isolated environment to support reproducibility; use a src layout to separate the package from repository files. Alternatives include pip/venv and a flat layout. This requires compatible local tools and dependency resolution.

## Local data directories

Separate raw, interim, processed, and sample data. Ignore all data by default; only explicitly approved non-sensitive sample data may be added intentionally. Alternatives include shared object storage, deferred until requirements are known. Local directories do not provide durable storage or governance.

## Research registry

Keep routine ingestion disabled while recording verified access and remaining permissions in the registry. Defer a full ingestion configuration until the source and operating requirements are verified.

## Pokémon TCG and documented API access

Prioritize Pokémon TCG and the Limitless Play API. Documented routes provide a known access model, explicit rate-limit headers, and structured standings and decklists for Play events. The initial Riftbound and RiftDecks scraping strategy is deferred because the documented API provides a direct path to the phase's tournament data. Preserve existing source notes. Coverage of the main site's championship database, completion semantics, and redistribution rights remain open. See the [Phase 0.2.1 investigation](data_sources/limitless_tcg.md).

## Phase 0.2.2a business and architecture decisions

| Decision | Rationale, alternatives and tradeoffs | Open question |
| --- | --- | --- |
| Model from business questions and canonical KPI IDs | Modeling each available response as a reporting table is initially faster. KPI-driven modeling exposes denominator, eligibility and missing source dependencies before warehouse design. | Which MVP cohorts will pass validation? |
| Separate logical B and C domains with shared keys | Separate warehouses duplicate event context. A single flat fact multiplies standing records by card rows. Shared dims and linked facts add joins while preserving grain. | Confirm physical deployment and performance requirements. |
| Preserve full standings | Ranked-only storage simplifies the sample but loses conversion denominators, participation and missingness evidence. Full standings increase storage and privacy governance needs. | Confirm retention and scope for longitudinal identity. |
| Separate gameplay cards and printings | Names alone can collapse distinct game identities and printings. Verified equivalence supports legal substitutions and comparable price joins at the cost of versioned mappings. | Find authorized catalog and legality evidence. |
| Track priority, readiness and implementation independently | A single implementation ranking conceals data blockers and may equate value with readiness. Explicit states require upkeep when evidence changes. | Reassess after schema profiling and the pilot. |
| Treat 300 as an engineering pilot ceiling | A fixed historical record target gives a benchmark but ignores comparable release and follow-up windows. Pilot evidence guides a later requirements-driven historical scope. | Determine accessible dates and sufficient historical coverage. |
| Scope claims to verified Play API access | Treating the main results site as equivalent overstates championship and geographical coverage. Explicit source boundaries limit early conclusions and leave room for authorized providers. | Verify completion, historical reach and retention/sharing rights. |
| Specify extension contracts before implementing them | Early placeholder clients and provider abstractions commit to unverified behaviors. Conceptual contracts defer implementation until capabilities and permissions are established. | Verify pagination stability, checkpoint semantics and provider identity rules. |

[Business catalog](business/kpi_catalog.md) · [Conceptual model](architecture/conceptual_data_model.md) · [Acquisition strategy](architecture/acquisition_extension_strategy.md)

## Phase 0.2.2b.0 profiling design

| Decision | Rationale and tradeoff |
| --- | --- |
| Separate generic discovery, source extraction and domain validity | A single analyzer can ship quickly but couples JSON shape to game rules. A small layered design allows independent tests and a future second provider. Limitless is the sole initial adapter. |
| Use typed paths with applicable parent denominators | Dotted path strings and total-record denominators can obscure punctuation and array multiplicity. Typed paths and root reach require more metadata and keep conditional coverage auditable. |
| Use offline snapshots and versioned reports | In-place annotations reduce file count but alter evidence. Independent output and manifest files keep profiles repeatable and original responses intact. |
| Publish discovery evidence as candidates | Empirical uniqueness and overlap guide modeling. Treating them as constraints risks false joins across provider or snapshot scopes. |
| Version executable requirements with one owner per field | Hand-maintained parallel catalogs can drift. Migrate overlapping metadata once and generate its Markdown projection, with formulas owned by canonical definition documents. |

Review traversal limits, sensitive-value handling, and snapshot resolution before expanding across sources. [Technical design](architecture/data_profiling_design.md) · [Output contracts](architecture/profiling_output_contracts.md)

## Phase 0.2.2b.1 schema discovery decisions

- Stream roots once with an explicit traversal stack. Aggregate parent kinds, container sizes and per-path occupancy to calculate exact complete-run missingness without replaying the input.
- Stop at the first ceiling breach and suppress derived missingness and rates for the partial run. This conservatively avoids interpreting unvisited branches as absent.
- Hash stable shape independently of counts. Path names can contain private identifiers, so the JSON-compatible result includes a sharing warning.
- Keep strict decoding separate from traversal. A byte ceiling and quote-aware nesting ceiling limit parsing. Already-parsed objects cannot supply duplicate-key evidence.

[API, limits and benchmark](architecture/schema_discovery_implementation.md)

## Phase 0.2.2b.2 statistical profiling decisions

- Reuse the structural traversal for scalar aggregation. Evaluate key tuples from caller-defined records, with wildcard paths excluded from keys. This keeps occurrence and record denominators independent.
- Tag values by native JSON type before comparison. Exact string equality and separately tagged numeric and boolean types preserve source identifiers. Treat both floating-point zeros as the same number.
- Use bounded exact frequency indexes and full-retention quantiles. When budgets are exceeded, preserve cardinality lower bounds and independent aggregates. Suppress join metrics if either side is incomplete.
- Evaluate caller-selected fields and explicit relationship mappings. Report sample-level candidates, and compute fan-out from frequency products without materializing rows. Defer exact logical-record duplicate detection and automated constraint verification.

[Statistical definitions, limits and benchmark](architecture/statistical_profiling_implementation.md)

## Phase 0.2.2b.3.0 operational database

Use MongoDB for shared operational storage of future normalized Dataset B and C entities. Raw JSON and manifests remain the evidence of acquisition. MongoDB provides document flexibility during contract discovery, with future indexes and domain validation needed for integrity. Preserve Parquet for interchange and DuckDB as an optional analytical engine. Use a dedicated loopback Compose service and volume so other projects can manage their own MongoDB installations independently. PyMongo uses one configurable connection implementation for local development and future Atlas deployment.

[Database design](architecture/database_design.md) · [Deployment and verification](architecture/database_deployment.md)

## Phase 0.2.2b.3.1 observed contract and storage proposal

Profile all archived standings and available decklist nodes using explicit record boundaries. Separate source-provided keys from snapshot-local lineage and extraction-derived joins. H1 supports a candidate tournament namespace and observations for standings, decks, entries and source printings. Preserve nulls, missing fields, and uncertain completion instead of selecting final-result cohorts. Propose separate deck-card documents for cross-deck queries, with embedded bounded deck summaries. Defer identity promotion, validators, collection creation and loading.

[Data quality](data_sources/limitless_data_quality.md) · [Observed contract](architecture/limitless_data_contract.md) · [Collection proposal](architecture/mongodb_collection_schema_proposal.md)

## Phase 0.2.2b.3.2 canonical normalization

Use versioned, provider-scoped tournament and printing IDs and separate snapshot-local observation IDs. Represent a coherent tournament observation group with listing, detail and standings evidence in the execution manifest. Preserve unknown completion and legality, omit player values, and retain malformed observations under explicit quarantine. Keep JSONL local and derive BSON documents from strict typed models. Database-owned timestamps and upserts belong to the loading phase.

[Normalization design](architecture/normalization_design.md) · [Final proposed loading contracts](architecture/normalized_entity_contracts.md)

## Phase 0.2.2b.3.3 business ingestion

Persist five business collections and two operational collections behind strict BSON validators and verified indexes. Use deterministic logical batch IDs for replay and preserve exact execution evidence in bounded attempt metadata. Publish through the succeeded batch document only after exact read-back and reference checks. Resolve the coherent observed cohort from immutable snapshots and reconcile current projections after publication.

Verify the dedicated Compose target on local operations. Keep H1 database writes blocked pending documented retention permission. Validate live write behavior in an isolated synthetic database. [Contracts](architecture/mongodb_collection_contracts.md) · [Ingestion](architecture/ingestion_design.md) · [Validation](architecture/database_validation.md)

## Phase 0.2.2b.4 KPI registry

Keep canonical definitions in Markdown and generate versioned machine-readable contracts through strict reconciliation. Use reviewed technical bundle mappings against Pydantic and BSON, preserve original implementation statuses and assess evidence dimensions independently. Select the first P0 MVP separately. Validate fixed calculation examples with published synthetic groups. The H1 database retention gate still applies. [Registry](business/kpi_registry.md) · [Gap analysis](business/kpi_gap_analysis.md) · [Result contract](architecture/metric_contracts.md)

## Phase 0.2.2b.5 pipeline orchestration

Use one explicit CLI and a fixed set of timed stages with local execution manifests. Verify named artifacts before reuse. Reuse the current ingestion publication mechanism and bind synthetic replays to the same guarded workspace and database. Preserve separate synthetic and H1 evidence contexts and share the existing real Limitless retention gate. [Pipeline design](architecture/pipeline_design.md)
