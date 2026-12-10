# TCG Intelligence

TCG Intelligence is an open-source portfolio project for competitive meta and market intelligence, initially focused on Riftbound. Players, analysts, and researchers need reliable ways to connect tournament trends, card adoption, and secondary-market signals over time.

The objective is to create reproducible datasets and evidence-grounded analysis, eventually supporting forecasting and an AI analyst. Card usage, secondary-market prices, and set adoption are proxies, not actual sealed-product sales; sealed sales data is currently unavailable.

## Status and architecture

Phase 0.1 establishes the Python project, configuration, local checks, and research templates. Automated data collection, a warehouse, dashboards, ML, and RAG/agents are planned, not implemented. The proposed flow is authorized sources ? raw data ? curated warehouse ? analytics, forecasting, and grounded assistance; see [architecture](docs/architecture.md) and [roadmap](docs/roadmap.md).

The initial stack is Python 3.12, uv, pandas, PyArrow, DuckDB, HTTPX, Beautiful Soup, Pydantic, pytest, Ruff, and JupyterLab. Future technology choices remain open.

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

## Data availability and legal limitations

Potential sources and their permissions, terms, coverage, schemas, and rate limits have not been investigated. All registry entries are disabled. Verify permissions before automated collection; do not bypass access controls or commit credentials or unapproved third-party datasets. Only explicitly approved, non-sensitive sample data may be committed. No source-code license implies rights to external datasets.
