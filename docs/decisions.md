# Architectural decisions

## Python 3.12, uv, and src layout

Use Python 3.12 and uv with a lockfile and an isolated environment to support reproducibility; use a src layout to separate the package from repository files. Alternatives include pip/venv and a flat layout. This requires compatible local tools and dependency resolution.

## Local data directories

Separate raw, interim, processed, and sample data. Ignore all data by default; only explicitly approved non-sensitive sample data may be added intentionally. Alternatives include shared object storage, deferred until requirements are known. Local directories do not provide durable storage or governance.

## Research registry

Keep sources disabled and permissions unknown pending investigation. This avoids implying access rights or operational readiness. A full ingestion configuration is deferred until source facts are verified.
