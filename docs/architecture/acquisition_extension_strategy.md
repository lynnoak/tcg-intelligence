# Acquisition extension strategy

## Verified access and open conditions

The existing investigator uses documented Limitless Play routes and records accessible results. The H1 run was anonymous and advertised 50 requests per 300 seconds. The authentication guide described an approved-key route for higher usage or deck rules. Historical pagination behavior, accessible date ranges, completion evidence and broader coverage remain unverified. The main Limitless results database serves a different collection from Play. Scope claims are limited to accessible Play records, with major championships and worldwide coverage unverified. There is no verified credential or commercial tier that guarantees access to historical records. Terms describe content rights, with API-specific long-term retention and redistribution unresolved. Raw responses remain local. [Access and rights evidence](../data_sources/limitless_tcg.md) · [Endpoint inventory](../data_sources/limitless_api_schema.md)

| Horizon | Goal | Delivery and validation |
| --- | --- | --- |
| H1 Initial investigation | 10 recent API-accessible PTCG entries, already collected in 0.2.1. | Use existing raw snapshots for schema and quality investigation. Sample completion and representativeness are unverified. |
| H2 Engineering pilot | Up to 300 accessible PTCG tournament entries. | Validate pagination, rate limits, caching, resumption, normalization, warehouse design and representative KPI logic in their approved phases. Record accessible date range and coverage, and report retrieved, eligible and excluded counts with reasons. Keep exclusions visible without substituting other events. |
| H3 Historical release cycles | Multiple release cycles with meaningful comparable pre/post windows. | Determine needed sample and period from the use cases, then expand only with verified access, terms, coverage and infrastructure. No fixed duration or count is guaranteed. |

## Proposed extension contracts

- Provider access: record approved auth scope, source terms, retention, versioned schema and rate policies. Secrets stay outside manifests. Honor rate headers, denial and retry semantics. A provider adapter should expose supported discovery, detail, standings and optional matches capabilities.
- Discovery: use verified pagination and date filters only when supported. Persist cursor/page, query, seen IDs, timestamp and observed coverage. Backfills should use resumable chunks and overlapping windows where permitted to handle ordering drift. Record gaps and stop reasons.
- Snapshot ingestion: store source-scoped identity, retrieval time, source timestamp if available, original payload hash, and replay manifest. Resume after checkpoint verification. Deduplicate unchanged payloads by hash with lineage, preserve revisions, and choose one snapshot per logical fact for each as-of view.
- Provider expansion: support additional authorized API access, permitted historical datasets, catalog providers, historical price feeds and additional games. Normalize through versioned source-to-canonical crosswalks, with explicit ambiguity handling, temporal semantics and permissions.
- Operational sequence: 0.2.2b profiles H1 locally, 0.2.3 verifies eligibility/completion and designs historical sampling, 0.2.4 builds reusable acquisition, 0.2.5 exercises H2, and 0.2.6 investigates enrichment. H3 is conditional across phases.

These are design contracts. The existing bounded investigator and offline replay remain the implementation baseline.

Raw snapshots remain authoritative. Future adapters and domain validation produce normalized records independently of storage, then approved repositories can load them into the shared MongoDB database. Parquet and optional DuckDB analytics are downstream. [Database design](database_design.md)
