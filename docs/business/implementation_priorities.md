# Implementation priorities

Priority describes delivery sequence, independently of commercial importance and current readiness. The [canonical catalog](kpi_catalog.md) owns per-metric assignments. All business metrics are planned or deferred.

| Priority | Scope and dependencies | Proposed acceptance criteria |
| --- | --- | --- |
| P0 Core MVP | Event volume and segmentation, observed standings and archetype mix, verified rank conversion, source-printing card and set composition. Requires validated provider contracts, snapshot selection and cohort evidence. | Reconcile counts to accepted snapshots, verify joins and denominators, test absent/null and duplicate behavior, render coverage and exclusions. Publish ranked results only when completion evidence exists. |
| P1 Extended | Longitudinal player keys, historical windows, catalog and prices, release dates, cost and association summaries. | Verify permission and identity mapping, document date/price/cohort policies, test censoring and as-of behavior, validate resolution/coverage by segment. |
| P2 Advanced | Matchups, association clustering, causal-design candidates, forecasts and recommendations. | Require appropriate granular data, explicit assumptions, temporal validation and baseline comparison, uncertainty, leakage tests and sensitivity across cohorts. |
| P3 Access dependent | Geography and commercial facts unavailable under verified source scope. | Keep deferred until authorized evidence, stable definitions and adequate quality are verified. No substitution of observed competitive proxies for commercial metrics. |

Approval of Phase 0.2.2a determines design scope only. Phase 0.2.2b should use H1 raw snapshots, the endpoint evidence, inspection outputs and the [field matrix](metric_data_requirements.md) to profile grain, types, nulls and absent paths, joinability, archetype and printing key candidates, duplicate cases and coverage by mode and rank. Audit evidence of completion and document unresolved fields for 0.2.3. Keep profiling descriptive and grounded in existing local evidence.
