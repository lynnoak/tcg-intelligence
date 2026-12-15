# Roadmap

**Data Engineering & Analytics Foundation, v0.3.0.** Implementation complete and validated with synthetic data. Private Portfolio v1 research is enabled under a scoped policy. Phase 1.2 completes the focused ML milestone on synthetic evidence. [Release notes](../CHANGELOG.md)

## Active product roadmap

1. **Foundation delivered.** Preserve Portfolio v1 bounds, retention controls, separate H1 archive and six adoption metrics. The other four adoption metrics remain deferred pending independent evidence.
2. **Phase 1.0 delivered.** [Set and Card Intelligence](dashboard.md), reproducible synthetic cohort, causal weekly interface and deterministic Top-5 printing contributions to set usage-share change.
3. **Phase 1.1 delivered.** [Synthetic one-week forecasting](architecture/forecasting.md) compares shared Ridge with two baselines on fiction-2. Predictive Intelligence displays independently selected methods and held-out results.
4. **Phase 1.2 delivered.** [Set anomaly detection](architecture/anomaly_detection.md) compares historical median/MAD with a shared Isolation Forest. Both approved ML tasks are complete.
5. **Phase 1.3 and 1.3.1.** [Private validation, catalog enrichment and retrospective ML evaluation](private_research.md). Keep results local and review code for GitHub synchronization.
6. **Next, Phase 2 LLM Tool Calling.** Implement and evaluate bounded read-only adapters against the [analytical contracts](architecture/ai_tool_contracts.md) after approval.
7. **Later, AI Analyst and release evaluation.** Review deterministic tools, retrieval over methodology, permissions, evidence quality and reproducibility before publication.

The phase records below preserve the original foundation scope and historical planning. Prioritize the active roadmap for new implementation.

## Phase 0 — Business and Data Source Investigation

- **0.1** Environment and Repository Initialization. Complete.
- **0.2.1** Limitless API Investigation and 10-Entry Sample. Complete with Conditional GO. [Results](data_sources/limitless_tcg.md)
- **0.2.2a** Business Requirements, KPI Framework and Data Requirements. [Design documents](business/README.md)
- **0.2.2b** Automated Schema Discovery and Data Profiling. [Technical design and acceptance gates](architecture/data_profiling_design.md)
  - **0.2.2b.0** Technical design and review preparation. Complete.
  - **0.2.2b.1** Generic schema discovery engine. Complete. [Implementation](architecture/schema_discovery_implementation.md)
  - **0.2.2b.2** Generic statistical profiling, candidate keys and relationship diagnostics. Complete. [Implementation](architecture/statistical_profiling_implementation.md)
  - **0.2.2b.3.0** Docker-based MongoDB Infrastructure Setup and Connectivity Validation. Complete. Compass confirmed by the developer. [Deployment](architecture/database_deployment.md)
  - **0.2.2b.3.1** Limitless Real Data Profiling, Data Contract Discovery and MongoDB Schema Proposal. Complete. [Contract](architecture/limitless_data_contract.md)
  - **0.2.2b.3.2** Limitless Normalization, Canonical Entity Models and Pokémon Domain Validation. Complete. [Design and H1 validation](architecture/normalization_design.md)
  - **0.2.2b.3.3** MongoDB Collection Modeling, Indexing, Loading and Validation. Implemented and validated with synthetic data. H1 dry-run passed and live H1 loading awaits retention permission. [Validation](architecture/database_validation.md)
  - **0.2.2b.4** KPI Registry and Business Requirements Gap Analysis. Complete. The registry reconciles 148 canonical KPIs, assesses offline H1 evidence, and selects 15 P0 metrics. Seven examples validated with synthetic data. Real H1 database loading remains pending retention permission. [Registry](business/kpi_registry.md)
  - **0.2.2b.5** Integrated Profiling and Data Processing Pipeline. Complete. Synthetic execution, interrupted-load recovery and replay were verified. H1 offline preflight passed and real database ingestion remains retention-blocked. [Pipeline guide](architecture/pipeline_design.md)
- **0.2.3** Focused API Validation and Card Identifier Matching. Feasibility probes complete. Historical listing reach verified and exact catalog match coverage measured. Historical decklist coverage, event completion and persistent retention remain open. [Results](data_sources/card_adoption_sources.md#phase-023-live-feasibility-results)
- **0.2.4** Deterministic Card Matching and Focused Acquisition Client. Complete. Scoped padding verified for five English sets. Historical planning and read-only clients tested offline. Persistent H2 collection awaits the applicable storage decision. [Design and commands](architecture/focused_card_acquisition.md)
- **0.2.5** Focused Data Acquisition and Analytics Bootstrap. Six source-based adoption metrics validated with published synthetic observations. Portfolio Dataset v1 supersedes H2-mini. Bounded validation and real persistent ingestion remain separate steps. [Bootstrap](architecture/card_adoption_bootstrap.md) · [Portfolio Dataset v1](architecture/portfolio_dataset_v1.md)
- **Portfolio ingestion integration.** Minimized evidence, publication, failure recovery and replay verified with a guarded synthetic cohort. The six adoption metrics are ready for synthetic dashboard development. Authorized real acquisition and ingestion remain gated by storage conditions. [Portfolio workflow](architecture/portfolio_dataset_v1.md#commands-and-gates)
- **Portfolio delivery validation.** Synthetic data ready for Dashboard. Real storage was blocked at this earlier checkpoint. H1 compatibility, six KPI denominators, weekly and monthly output, and database isolation verified. [Measured status and Compass guide](architecture/portfolio_delivery_validation.md)
- **0.2.6** Card Catalog, Set Metadata and Pricing Source Investigation. Planned.

## Phase 1 — Data Foundation and Data Warehouse

Normalize source records, resolve card identities and validate data quality. Build shared dimensions, tournament and standing facts, deck and card facts, and Dataset B/C analytical marts.

## Phase 2 — Business Analytics and Dashboard

Implement and validate P0 tournament, card and set KPIs and business dashboards. Add extended analytics where dependencies are satisfied.

## Phase 3 — Advanced Analytics, ML and RAG/Agent

Study product adoption over historical cycles, card associations, secondary markets and affordability. Forecast when history is sufficient. Build evidence-grounded SQL and RAG tools and evaluate the AI Analyst.

## Phase 4 — Evaluation, Deployment and Documentation

Validate end to end, test reproducibility and performance, deploy, and prepare portfolio and interview documentation.

## Cross-phase historical expansion

H1 is the existing 10-entry sample. The H2 engineering pilot targets up to 300 accessible entries. H3 historical acquisition spans multiple release cycles when access, availability, permissions, infrastructure and coverage are verified. Final scope depends on business analysis and available evidence. [Acquisition strategy](architecture/acquisition_extension_strategy.md)
