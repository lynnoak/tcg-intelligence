# Proposed architecture

Normalize authorized observations into a shared MongoDB operational database for Datasets B and C. Parquet is the planned analytical interchange format. Optional DuckDB marts can share conformed dimensions and serve dashboards, deterministic SQL tools, predictive services and a future AI Analyst. RAG supplies definitions and source context, while analytical tools calculate results and expose denominator, scope and evidence lineage.

Phase 0.2.1 uses the documented Limitless Play API for a bounded Pokémon TCG sample. Original responses and hashed manifests are the authoritative acquisition evidence. Temporary interim outputs profile fields and coverage. Both locations are Git-ignored. Phase 0.2.2b.3.0 establishes local Docker MongoDB and a configurable PyMongo connection. Phase 0.2.2b.3.3 implements the operating collections, validated idempotent loading and observation selection. H1 database loading requires documented retention permission. Production ingestion and downstream analytics remain planned.

- **Dataset A — Raw Data and Provenance.** The existing foundation stores source-specific immutable responses, collection times, manifests, request metadata and hashes for audit and offline replay. Business eligibility belongs in later views.
- **Dataset B — Tournament Intelligence.** Proposed tournament and full standing facts support participation, engagement, format and archetype analysis without requiring card lists. Use versioned organizer, player and archetype dimensions. Match facts are a future extension.
- **Dataset C — Card & Market Intelligence.** Proposed deck, card-entry and price facts distinguish gameplay cards, printings, sets and market products. Decks join to B through standings. Views can select Top 8, Top 16, Top 32 or all available decks.

The three datasets are logical domains. Their proposed normalized foundation supports historical snapshots, source-scoped keys and verified identity mappings. [Conceptual model](architecture/conceptual_data_model.md) · [Acquisition strategy](architecture/acquisition_extension_strategy.md) · [KPI catalog](business/kpi_catalog.md)

[Operational storage design](architecture/database_design.md) · [Deployment and validation](architecture/database_deployment.md)

Verified Limitless snapshots now produce typed tournament, standing, deck, deck-card and source-printing JSONL. Observation groups retain coherent source evidence and the Pokémon checks apply independently of persistence. [Normalization design](architecture/normalization_design.md) · [Loading contracts](architecture/normalized_entity_contracts.md)

The standalone database publishes batches through one verified status transition. Historical and latest-cohort queries use published snapshots and their immutable children. Tournament and printing projections reconcile after publication. [MongoDB contracts](architecture/mongodb_collection_contracts.md) · [Ingestion design](architecture/ingestion_design.md)

The generated KPI registry connects the canonical Markdown to implemented scalar paths and scoped evidence. Future analytical tools can use it to identify canonical definitions, prerequisite data, eligible cohorts and result metadata. Synthetic prototypes validate representative arithmetic and observation selection. [Registry](business/kpi_registry.md) · [Result contract](architecture/metric_contracts.md)

The integrated pipeline records stage dependencies and evidence in a private execution manifest. Synthetic apply exercises the guarded database workflow. Named H1 archives support offline inspection and real database ingestion remains retention-blocked. [Pipeline design](architecture/pipeline_design.md)
