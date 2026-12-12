# TCG Intelligence — Competitive Ecosystem, Product Adoption & Market Intelligence Platform

TCG Intelligence is an independent portfolio project focused on the Pokémon Trading Card Game, unaffiliated with Pokémon, Limitless TCG or any publisher. It is designed for hypothetical organized play, product, design, market intelligence and community teams, as well as organizers, retailers, competitive players and analysts.

The [business framework](docs/business/README.md) connects decisions to versioned KPI definitions and data requirements across competitive ecosystem health, new set performance, and market demand and competitive affordability. Competitive usage and set adoption are demand proxies. Price signals support estimated deck acquisition costs. Publisher sales and actual player purchase data are unavailable.

## Status and architecture

Phase 0.2.2a specifies business requirements, KPI definitions and the conceptual warehouse. Dataset A is the existing raw provenance foundation. Dataset B is proposed tournament and standings intelligence. Dataset C is proposed card, deck and market intelligence, linked through shared warehouse dimensions. KPI computation, production acquisition, warehouse tables, dashboards, ML and RAG/Agent tools remain planned. [Architecture](docs/architecture.md) · [Roadmap](docs/roadmap.md)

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

## Project language

English is the default for project-authored code, documentation, development workflows, and user-facing messages. Future interfaces use English as their default and fallback and can add other languages when needed. Project text uses UTF-8 where supported. Source data and intentional multilingual fixtures keep their original Unicode text and provenance. Language preferences are independent of data encoding, currency, timezone, and regional formatting. [Contributor policy](AGENTS.md#project-language-and-internationalization-policy)

## Data availability and legal limitations

The [source registry](configs/sources.yaml) is for research. Limitless Play is the primary candidate, and the Riftbound sources are deferred. The experiment keeps raw and derived data local under Git-ignored directories. Redistribution rights remain unverified. Only explicitly approved, non-sensitive sample data may be committed.

The current implementation uses documented Limitless Play routes and is limited to accessible recent entries. Phase 0.2.1 validated 10 entries with completion unverified. Play and the main Limitless tournament database cover different collections. Historical pagination, accessible dates, major championship coverage, completion evidence and long-term retention remain open. The sample ran anonymously under an advertised 50 requests per 300 seconds. [Investigation](docs/data_sources/limitless_tcg.md)

The next acquisition milestone is an engineering pilot of up to 300 accessible entries. Historical acquisition across multiple product release cycles is conditional on access, permissions, source coverage and data availability. Planned extensions include resumable pagination and backfills, incremental updates, documented date filters where supported, additional authorized access and tournament providers, permitted historical datasets, card catalogs, historical prices and additional games. [Acquisition strategy](docs/architecture/acquisition_extension_strategy.md)
