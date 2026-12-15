# TCG Intelligence — Card Adoption & Product Intelligence Platform

**Phase 1.3** enables bounded private Portfolio v1 research under an explicit local policy. See the [execution, dashboard and real model guide](docs/private_research.md). Earlier retention and synthetic results below describe their original scope.

TCG Intelligence is an independent Pokémon TCG portfolio project for distributors, wholesalers and retailers. The local synthetic dashboard explains observed card usage and expansion-set adoption. The project is unaffiliated with Pokémon, Limitless TCG or any publisher.

The active scope covers recorded card printings, expansion sets and optional secondary-market prices. Tournament and standing data provide context and provenance. Usage describes observed competitive deck composition. Sales, inventory demand, sealed purchases and consumer market share are outside the evidence. Real H1 database loading remains blocked pending documented retention permission. [Active requirements](docs/business/card_adoption_scope.md) · [Source confirmation](docs/data_sources/card_adoption_sources.md)

## Status and architecture

The [Dashboard MVP](docs/dashboard.md) reads two separately guarded fictional Portfolio Dataset v1 cohorts. Real acquisition and persistent ingestion remain gated by the storage decision. The delivery validation includes measured database sizes, six reconciled metrics and exact query and Compass examples. [Portfolio delivery validation](docs/architecture/portfolio_delivery_validation.md)

- Bounded real API feasibility checks verified Limitless Play pagination and exact or reviewed padding matches to five English TCGdex sets. The existing real H1 archive supports offline exploratory analysis. [Source confirmation](docs/data_sources/card_adoption_sources.md)
- Portfolio Dataset v1 freezes 13 complete UTC weeks, samples up to five online Standard tournament candidates per week and retains eligible observations from unique source placements 1–64. Minimized evidence records selection and coverage, original response digests and a verified retained payload hash. The real cohort has not been acquired or ingested. [Sampling and evidence contract](docs/architecture/portfolio_dataset_v1.md)
- Generic JSON schema discovery and statistical profiling feed typed normalization and data-quality checks. The local MongoDB loader verifies references, publishes coherent observation groups, and supports interrupted-load recovery and idempotent replay. [Architecture](docs/architecture.md)
- The query interface provides card inclusion, total copies, mean copies per including deck, set penetration, set usage share, and Top-5 concentration. It returns date and identity filters, rankings, weekly or monthly slices, denominators, coverage and provenance. All six metrics were validated against published synthetic data. [Analytics bootstrap](docs/architecture/card_adoption_bootstrap.md)

**Phase 1.1** adds Predictive Intelligence alongside Set and Card Intelligence. The [forecasting report](docs/architecture/forecasting.md) compares two baselines with shared Ridge models for next-week penetration and usage share. Last Value won both synthetic development comparisons. **Phase 1.2** completes the focused ML milestone with [set anomaly detection](docs/architecture/anomaly_detection.md), signed growth explanations and a [read-only tool contract](docs/architecture/ai_tool_contracts.md). See the [synthetic walkthrough](docs/dashboard.md). LLM tool calling, RAG and agent development remain planned. [Changelog](CHANGELOG.md) · [Roadmap](docs/roadmap.md)

The engineering foundation is implemented and validated with synthetic data. The following phase history records the broader design that preceded the scope revision. The original 148-KPI catalog and 15-MVP selection remain historical baselines.

Phase 0.2.2a specifies business requirements, KPI definitions and the conceptual warehouse. Dataset A is the existing raw provenance foundation. Dataset B is proposed tournament and standings intelligence. Dataset C is proposed card, deck and market intelligence, linked through shared warehouse dimensions. Production acquisition, warehouse tables, ML and RAG/Agent tools remain planned. [Architecture](docs/architecture.md) · [Roadmap](docs/roadmap.md)

The initial stack is Python 3.12, uv, pandas, PyArrow, DuckDB, HTTPX, Beautiful Soup, Pydantic, pytest, Ruff, and JupyterLab. Future technology choices remain open.

Phase 0.2.2b.1 adds a standalone offline JSON schema discovery API with typed paths, conditional missingness and resource limits. [API and synthetic examples](docs/architecture/schema_discovery_implementation.md)

Phase 0.2.2b.2 adds bounded scalar statistics, duplicate diagnostics, candidate keys and explicit join coverage for caller-defined records. [Statistical profiling API and synthetic results](docs/architecture/statistical_profiling_implementation.md)

Phase 0.2.2b.3.0 adds local MongoDB infrastructure for future normalized business entities. Raw JSON and manifests remain acquisition evidence. Parquet and optional DuckDB analytics are planned. [Database design](docs/architecture/database_design.md)

Phase 0.2.2b.3.1 profiles the existing H1 Limitless snapshots offline, including all standings and decklists. It proposes operational MongoDB collections without applying them. [Data quality](docs/data_sources/limitless_data_quality.md) · [Collection proposal](docs/architecture/mongodb_collection_schema_proposal.md)

Phase 0.2.2b.3.2 produces versioned local JSONL for five normalized entities. The workflow verifies input hashes and references and applies initial Pokémon deck checks without using MongoDB. [Normalization and replay](docs/architecture/normalization_design.md) · [Normalized entity contracts](docs/architecture/normalized_entity_contracts.md)

Phase 0.2.2b.3.3 implements guarded MongoDB schema initialization, idempotent ingestion and verified observation publication. Live integration passed with synthetic fixtures. H1 works in dry-run mode and database writes remain blocked pending retention permission. [Loader commands](docs/architecture/ingestion_design.md) · [Validation results](docs/architecture/database_validation.md)

Phase 0.2.2b.4 generates a validated registry for all 148 canonical KPIs, assesses H1 data gaps, and specifies 15 existing P0 metrics for the first analytics MVP. Seven representative calculations were checked against synthetic data in Python and MongoDB. [Registry and commands](docs/business/kpi_registry.md) · [H1 gap analysis](docs/business/kpi_gap_analysis.md)

Phase 0.2.2b.5 integrates source checks, profiling, normalization, guarded storage, cohort selection and metric validation in one CLI. [Pipeline Quick Start](docs/architecture/pipeline_design.md#quick-start)

## Repository

- `src/tcg_intelligence/`: application package and configuration
- `configs/`: preliminary disabled source registry
- `data/`: raw, interim, processed, and sample directories
- `docs/`: architecture, decisions, roadmap, and investigation templates
- `scripts/`, `notebooks/`, `tests/`: local checks, demonstration, and tests
- `.github/workflows/`: continuous integration

## Local setup

Install Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/), then run from the project root:

```bash
uv sync --locked
uv run python scripts/check_environment.py
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
```

Copy `.env.example` to `.env` only if overrides are needed. Relative data paths resolve against the configured project root. The environment check is offline. Launch Jupyter with `uv run jupyter lab`.

## MongoDB Quick Start

With Docker and Docker Compose available, check that port 27018 and the dedicated Compose resources are available, then run from the project root.

```powershell
uv sync --locked
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose config --quiet
docker compose up -d --wait --wait-timeout 90 mongodb
uv run --offline python scripts/check_database.py
uv run --offline python scripts/initialize_database.py
uv run --offline python scripts/check_mongodb.py
uv run --offline python scripts/initialize_business_schema.py
uv run --offline python scripts/verify_database.py
```

This uses an unauthenticated local server at `mongodb://127.0.0.1:27018/`. Keep its named volume during normal development. [Deployment, daily commands, and Compass](docs/architecture/database_deployment.md)

### Synthetic portfolio regression fixture

After MongoDB setup, choose a new evidence directory and unused synthetic database name. This exercises mocked acquisition, Top-64 minimization, publication, failure recovery and replay. It requires no live data API calls.

```powershell
uv run --offline python scripts/run_portfolio_ingestion.py --mode synthetic --evidence-dir data/processed/portfolio/demo --target tcg_intelligence_ingestion_test_01234567 --apply
uv run --offline python scripts/query_card_adoption.py --synthetic-database tcg_intelligence_ingestion_test_01234567 --portfolio-evidence data/processed/portfolio/demo --metric C1-001 --start 2026-01-01 --end 2026-01-05 --set-code TEST --collector-number 001
```

## Project language

English is the default for project-authored code, documentation, development workflows, and user-facing messages. Future interfaces use English as their default and fallback and can add other languages when needed. Project text uses UTF-8 where supported. Source data and intentional multilingual fixtures keep their original Unicode text and provenance. Language preferences are independent of data encoding, currency, timezone, and regional formatting. [Contributor policy](AGENTS.md#project-language-and-internationalization-policy)

## Data availability and legal limitations

The [source registry](configs/sources.yaml) is for research. Limitless Play is the primary candidate, and the Riftbound sources are deferred. The experiment keeps raw and derived data local under Git-ignored directories. Redistribution rights remain unverified. Only explicitly approved, non-sensitive sample data may be committed.

Phase 0.2.1 validated 10 H1 entries with completion unverified. Later documented listing probes reached beyond six months and did not verify continuous historical decklist coverage. Limitless Play and the main Limitless tournament database cover different collections. [Investigation](docs/data_sources/limitless_tcg.md) · [Historical listing probes](docs/data_sources/card_adoption_sources.md#phase-023-live-feasibility-results)

Persistent real Portfolio Dataset v1 storage remains pending a documented data-use decision. Raw API responses and new detailed real-data outputs stay outside Git. The synthetic workflow supports development independently. [Portfolio commands and storage gate](docs/architecture/portfolio_dataset_v1.md#commands-and-gates)
