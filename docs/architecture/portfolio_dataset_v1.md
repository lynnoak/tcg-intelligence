# Portfolio Dataset v1

**Phase 1.3** enables bounded private Portfolio v1 research under an explicit local policy. See the [execution, dashboard and real model guide](../private_research.md). Earlier retention and synthetic results below describe their original scope.

The portfolio uses the existing dedicated local Docker MongoDB, offline artifacts, and the published observation model. The first demonstration covers data engineering, adoption analytics, dashboard functionality and later deterministic LLM tool calling, RAG and agent evaluation. Atlas, automated recurring collection, wider historical acquisition, prices, player and match analysis, organizer analytics, and full legality validation are deferred. Synthetic demonstration data stays separate from real observations.

## Frozen scope

Use 13 complete UTC ISO weeks ending on an explicitly supplied Monday. The acquisition report records the inclusive start and exclusive end. The weekly stratified sampler uses seed 2026, up to 5 candidates per week, and 65 overall. The source cohort is Pokémon TCG Standard online. Verify online mode after selection and report exclusions without replacing them. The 64-standing cap permits at most 4,160 selected participant observations and at most 4,160 decks. H2-mini is canceled as a separate milestone. The six-month sizing scenario is historical planning evidence. H1 remains a correctness and ingestion-validation archive. Never download it again or append it automatically. Any reuse must independently satisfy the same date, selection, mode and placement policy.

## Ranking and cohort coverage

Read explicit native integer placements 1–64 inclusive. Sort by placement and preserve the original source offset for lineage. Exclude missing or null, non-integer (including boolean) and out-of-range placements. When multiple rows claim a valid rank, exclude **every row at that rank** and report the rank and number of rows. This also covers exact duplicate rows. Never infer rank by response order or resolve an ambiguous rank with identity fields. Keep qualifying rows without decklists and disclose missing, structurally invalid and otherwise ineligible lists. Never replace them with lower placements.

The supported plan reads documented standings in memory. Server-side Top 64 semantics are unverified, so the client adds no rank parameter. The wire response is still a full standings response. Exact response-body hashes accompany the request ledger, and per-event standings evidence reports the digest and placement collisions. Only curated output contains counts and provenance. The opt-in normalizer uses the same selector, generates scope-specific group and child identities, and does not put placement, player fields, record, drop or archetype into the selected standing documents. H1's default archive normalization and identity rules remain intact. Both the probe and normalizer are in-memory paths for the new cohort.

Disclose separately reported participants, original observed standings, qualifying observations, lists supplied among those observations, structurally valid lists and eligible decks. Also disclose exclusions, missing lists and attribution coverage. Preserve unknown completion. Describe measurements as observed adoption among sampled Top-64 standings. It cannot establish global market share, all-participant adoption, purchases, sealed sales, consumer demand or verified final performance.

The six formulas remain those in the [analytics bootstrap](card_adoption_bootstrap.md). Use one verified published group per event and a named portfolio acquisition with per-group coverage tied to the standings hash. Card inclusion divides by eligible printing-assessable decks, and set penetration divides by eligible set-assessable decks. Neither uses reported attendance or all standings as the denominator. The query keeps cohort coverage separate from its existing storage-based sample and computes unknown completion explicitly. TCGdex remains independent of core metrics.

## Resource targets

| Item | Limit or estimate |
| --- | --- |
| Candidate events / tournament snapshots | 65 |
| Retained standings and decks | Up to 4,160 each |
| Positive-quantity card entries | About 105,632 at H1 entries-per-deck density. At most 249,600 when every eligible 60-card deck contains 60 entry rows. |
| Source printings | At most one distinct printing per entry. Use a separate cardinality assumption for sizing. |
| Observation groups | Up to 65, with one published group per retained event in the dataset |
| Ingestion runs | 1 for a single logical acquisition. Retries reuse its run record. |
| API attempts | Hard cap of 200 including discovery, details, standings, retries and any necessary catalog requests sharing that budget |
| Allocated MongoDB, indexes included | Planning target of 300 MiB |
| Retained portfolio artifacts | Planning target of 1 GiB, excluding Docker images and development environments |

With 4,160 eligible decks and H1's approximately 25.4 entry rows per deck, allow roughly 158 MiB logical BSON, 53–189 MiB allocated MongoDB with indexes and 140 MiB of normalized artifacts. The model uses H1 per-row sizes, 2,000 printings as a sensitivity assumption and the earlier compression/index planning ranges. At the 60-entry ceiling that model rises to about 353 MiB logical BSON and 118–427 MiB allocated MongoDB. Full stored responses are excluded. The rank cap saves retained storage and does not shrink responses or reduce the number of API requests. After authorized ingestion, verify document counts, logical BSON, allocated collection storage, actual index size and retained artifact bytes before accepting the dataset against these targets.

Plan for around 25 discovery pages, up to 65 details and 65 standings calls, or roughly 155 ordinary requests. If five catalog inventory requests are needed, about 40 attempts remain for extra pages and retries. The cap applies to attempts rather than successes. Exhaustion leaves coverage explicitly partial or events uninspected. Core metrics do not require new catalog requests.

## Minimized evidence and publication

The `limitless-portfolio-minimized/1` archive contains exactly two files. `observations.json` retains sampled event context, coverage counts, source offsets, missing and invalid list states, and quantities and source identifiers from eligible decks. It excludes rank, player attributes, whole invalid decklists and out-of-cohort rows. `manifest.json` records scope and execution limits, candidate outcomes, the acquisition timestamp, request status and original response digests, the minimized payload digest and byte count, and selection, processing and normalization versions.

The reader checks the retained inventory, strict schema, payload hash, request ledger, counts and eligibility. It deterministically runs the existing entity normalizer and reference validator from the minimized evidence. During normalization, original response digests label provenance. Virtual snapshot paths and pointers refer to the reconstructed minimized view. A retained original digest cannot independently reprove discarded responses, source ranks or discovery completeness. The format relies on the capture-time selection and its recorded diagnostics for those facts. The H1 full archive reader still independently verifies the preserved original responses.

The existing loader handles staging, read-back, idempotency, interruption recovery and publication under the same validators and indexes. Portfolio batches use a distinct logical identity namespace. Default full-standing reads exclude those batches. Portfolio reads require a named acquisition and verified coverage for the selected groups. Shared mutable projections are operational summaries. Analytical queries use published snapshots and keep portfolio and full-standing cohorts separate.

An ineligible list is represented by a retained standing and explicit minimized coverage, with no business deck or card rows. The normalized standing uses an absent list payload in those cases. Use the independent portfolio coverage counters for supplied, missing and invalid lists. The metric denominators use only eligible decks, with attribution scoped to each formula.

## Commands and gates

Choose the exact end Monday at execution. The example uses 7 December 2026 and produces aggregate results and provenance without saving raw responses. Run a separately authorized bounded validation first as appropriate, using a lower request budget without changing the sample definition.

```powershell
uv run --offline python scripts/plan_card_acquisition.py --live --portfolio-v1 2026-12-07 --max-pages 45 --request-budget 200 --observe
```

The integrated command uses one discovery pass, a shared 200-attempt ceiling, and the same minimized archive for normalization and read-back. Authorized dry-run checks a named existing archive or prints a dated plan offline. Apply checks the existing retention decision before any API access, archive creation or database contact. An explicit local policy is required for real writes. After a permitted acquisition, repeating apply with the same completed evidence directory replays ingestion without calling the API. Partial acquisitions remain unpublishable.

```powershell
uv run --offline python scripts/run_portfolio_ingestion.py --mode authorized --policy real_local_research --target tcg_intelligence --evidence-dir data/processed/portfolio/portfolio-v1 --end 2026-12-07 --request-budget 200 --dry-run
uv run --offline python scripts/run_portfolio_ingestion.py --mode authorized --policy real_local_research --target tcg_intelligence --evidence-dir data/processed/portfolio/portfolio-v1 --end 2026-12-07 --request-budget 200 --apply
```

For a synthetic run, choose a new evidence directory and unused guarded synthetic database name. The six mock HTTP attempts are local. The command forces a failure before publication, checks visibility, retries, verifies the batch and replays it. An explicit portfolio query can subsequently read the published fixture.

```powershell
uv run --offline python scripts/run_portfolio_ingestion.py --mode synthetic --evidence-dir data/processed/portfolio/demo --target tcg_intelligence_ingestion_test_01234567 --apply
uv run --offline python scripts/query_card_adoption.py --synthetic-database tcg_intelligence_ingestion_test_01234567 --portfolio-evidence data/processed/portfolio/demo --metric C1-001 --start 2026-01-01 --end 2026-01-05 --set-code TEST --collector-number 001
```

The existing archive-based ingestion CLI continues to verify H1. Its apply operation remains retention-blocked.

```powershell
uv run --offline python scripts/load_normalized_data.py --run-id 20261210T142049Z-f8e714e7 --normalization-id 20261211T141902Z-9fb76d59 --dry-run
```

Keep permitted temporary analysis, private storage and public aggregate publication separate. Never publish raw real API datasets. Dashboard development can use the published synthetic portfolio cohort and the six validated metrics independently of private research.

The retained validation database is `tcg_intelligence_ingestion_test_8c25b4ec`. The two synthetic events supplied 75 standings, of which 65 qualified. Three supplied lists yielded two eligible decks. The interrupted batch had zero selectable groups, and replay inserted zero records. The verified minimized evidence is under `data/processed/portfolio/final-verified-0064/`, which is Git-ignored.

The earlier real delivery preflight halted at the storage decision. The [measured validation and Compass guide](portfolio_delivery_validation.md) records H1 compatibility, current local storage and the synthetic Dashboard handoff.
