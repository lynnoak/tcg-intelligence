# Architecture

## Active card adoption architecture

The [local Streamlit dashboard](dashboard.md) supports separate fiction-1 and fiction-2 cohorts. Mock HTTP observations pass through the existing minimizer, normalization, verified ingestion and publication. The shared adoption snapshot groups selected observations once per requested interval and retains aggregate counters in memory. KPI rows, signed printing contributions and weekly JSON features reuse these counters. Plotly renders the two descriptive pages. No player data or new derived collections are required.

The [focused ML contract](architecture/set_level_machine_learning.md) covers one-week set adoption forecasting and set anomaly detection. Top-5 growth contributions are deterministic. An explicit offline [forecasting build](architecture/forecasting.md) consumes fiction-2 weekly features. Predictive Intelligence checks local JSON hashes and displays forecasts and evaluation without fitting models. The [anomaly build](architecture/anomaly_detection.md) reads frozen fiction-2 weekly observations, attaches signed growth contributions from the verified published cohort and writes separate local JSON artifacts. [Future tool contracts](architecture/ai_tool_contracts.md) describe read-only integration. AI Analyst remains deferred.

The minimized Portfolio Dataset v1 workflow has verified synthetic publication and analytics. Its Dashboard-facing interface uses published snapshots and explicit cohort coverage. [Measured delivery status](architecture/portfolio_delivery_validation.md)

Reuse the verified acquisition archive, normalized deck, deck-card and source-printing entities, MongoDB ingestion and published observation selector. Tournament and standing records supply cohort context and provenance. Analytical projections omit player name, identifier and country. Retain the source namespace internally and expose recorded printing identity as game, set code and string collector number within that namespace.

After catalog rights and exact join coverage are verified, propose a small `card_sets` collection keyed by game, source set code and catalog edition scope. Store set name, exact catalog ID, verified release dates tagged by date kind and region or platform, and source reference and mapping version. Validate inventory membership from a permitted versioned catalog artifact before utilization reporting. Consider `card_prices` only after a provider, exact printing attribution and terms are verified. A minimal price observation would carry printing key, source, timestamp, currency, price type and available variant evidence. Player, match, organizer, gameplay equivalence and marketplace product collections are deferred. The implemented collections and retention gate remain in place. [Active requirements](business/card_adoption_scope.md) · [Source and rights review](data_sources/card_adoption_sources.md)

## Historical design baseline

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
