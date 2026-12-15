# Phase 1.3 | Private Portfolio v1

The default policy is `synthetic`. Only `real_local_research` enables the minimized Portfolio path. H1 loading remains closed. Both `real_public` and `real_commercial` are disabled. The owner approved this bounded local experiment. This internal decision confers no third-party rights. The [Play API](https://docs.limitlesstcg.com/developer.html), [terms](https://play.limitlesstcg.com/tos) and [TCGdex set endpoint](https://tcgdex.dev/rest/set) were reviewed for this scope. Respect access denials and stop on applicable restrictions. Keep datasets, model outputs, exports and screenshots private. Do not share the server through a proxy or tunnel.

## PowerShell runbook

Use the existing project MongoDB and run from the repository root. Set the policy in this shell only. The first apply below documents the original acquisition. Use replay for the retained cohort. Never delete the ledger to trigger another collection.

```powershell
$env:TCG_DATA_USE_POLICY='real_local_research'
uv run --offline python scripts/run_portfolio_ingestion.py --mode authorized --policy real_local_research --target tcg_intelligence --evidence-dir data/processed/portfolio/portfolio-v1 --end 2026-12-07 --request-budget 200 --dry-run
uv run --offline python scripts/run_portfolio_ingestion.py --mode authorized --policy real_local_research --target tcg_intelligence --evidence-dir data/processed/portfolio/portfolio-v1 --end 2026-12-07 --request-budget 200 --apply
uv run --offline python scripts/run_portfolio_ingestion.py --mode authorized --policy real_local_research --target tcg_intelligence --evidence-dir data/processed/portfolio/portfolio-v1 --end 2026-12-07 --request-budget 200 --apply --replay
```

The fixed interval is September 7 through December 6, 2026 UTC. Seed 2026 selects up to five Standard candidates per week before checking online status. No replacements. Reserve up to 45 initial listing calls and 130 detail and standings calls. Retries consume the same 200 attempts and catalog enrichment uses remaining capacity only. The client also paces Play locally at 50 calls per 301 seconds. Only unique valid source placements 1 through 64 qualify. Completion stays unknown. No player fields or full standings bodies are archived. Original response hashes document acquisition and cannot reconstruct or independently verify discarded bodies.

Under ignored `data/processed/portfolio/`, `portfolio-v1` contains the retained manifest and hash-verifiable observations. Its sibling `private-v1` holds the execution ledger, catalog, publication, replay, analytics, model evidence and screenshots. Review the 300 MiB allocation including indexes and 1 GiB artifact ceiling before any future run. Do not combine with H1 or either fictional cohort.

## Offline analytics and dashboard

The first command below builds the six metrics, contributor examples, weekly features, both forecast evaluations and both anomaly methods together. It fits models in memory and stores predictions, scores and evidence. No serialized estimator is needed. The dashboard checks the analysis manifest against the source, catalog and batch. Missing or stale model files disable predictive output.

```powershell
$env:TCG_DATA_USE_POLICY='real_local_research'; uv run --offline python -m tcg_intelligence.pipeline.private_analytics
$env:TCG_DATA_USE_POLICY='real_local_research'; uv run --offline streamlit run dashboard.py --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false --server.port 8514
```

Open [the local dashboard](http://127.0.0.1:8514). The Dataset radio starts on Real Data — Portfolio v1. Select Synthetic Demo — fiction-2 for the existing simulated results and switch back to inspect research evidence. Use the Workspace radio for sets, cards and prediction. Filters preserve denominators. Verified English names supplement source identifiers. Unmapped codes remain usable. Use `$env:TCG_DATA_USE_POLICY='synthetic'` before restarting for a synthetic-only session.

## Phase 1.3.1 | Catalog refresh and retrospective comparisons

Keep the original private-v1 files. The offline build reads the retained catalog-v2 inventories and requests.json under that directory. It verifies inventory hashes, independent named printing references and uniform three-digit numbering before extending padding to unlabeled observations. Numeric reconciliation requires a unique source and inventory number. Exact strings take priority. Names must agree where available. Overlapping 30th Celebration and Classic Collection numbers require independent named evidence. Promotional series have no single date. Black Bolt and White Flare use the later of two conflicting catalog dates for conservative eligibility. See the [Limitless set index](https://limitlesstcg.com/cards) and [TCGdex English inventory](https://api.tcgdex.net/v2/en/sets).

The source observations contain no new card-name labels. The extended inventory rule verifies identifiers at catalog level and does not establish a name independently for every submitted deck entry. The execution ledger counts manual external checks as well as TCGdex requests. Do not repeat online collection during offline rebuilds.

The original outputs remain in private-v1. The release-only control is under catalog-v2/release-only. The main catalog-v2 analysis uses four availability states. A verified full release week qualifies as verified_released. A full pre-release week is verified_pre_release and excluded. An otherwise unverified or partial week with positive observed share is observed_active for that week alone. Other cases remain unknown. Forecasting and anomaly methods consume historical KPI values without release-age features. Unknown zero usage never supplies a label or predictor. Future activity cannot fill a prior gap. The forecast opportunity count may exceed the number of usable labels.

The watchlist displays separate Last Value and three-week mean references using one and three eligible previous weeks respectively. Ridge still requires all six inputs and at least 30 training examples across three weeks. Common evaluation rows and development selection rules are unchanged. Repeated evaluation on previously inspected weeks is retrospective. The development-selected estimate has no prospective validation. The December 7 target is historical and strict forecasts remain unavailable.

## Evidence and evaluation

Inspect `analytics.json` for weekly selection, denominators, rankings, month boundaries and signed contributions. Changes describe arithmetic decomposition only. Sampled competitive usage does not measure sales, inventory demand, ownership, market share, purchases or global adoption. A set is not a unique sealed SKU.

Strict `weekly.json` respects observation timestamps. Historical collection took place after the December 7 forecast cutoff, so point-in-time predictions are unavailable. The separate `calendar.json` experiment assumes immediate availability after each tournament week. Its earlier-week features support retrospective diagnostics only. Gaps and low coverage prevent eligibility. Phase 1.3.1 also assesses positive activity without a known date as described below. No synthetic observations enter the experiment.

The [forecasting protocol](architecture/forecasting.md) uses expanding prior weeks and independent targets. November 2, 9 and 16 are development weeks. November 23 and 30 are held out. Compare common rows with all three predictions. Require all three development origins, then accept Ridge only with at least two weekly wins, 5% lower MAE and no RMSE increase against the best baseline. Otherwise select that baseline if comparison is possible. Top-three overlap needs six sets and three positive changes. Inspect `evaluation.json` for paired denominators and availability.

[Anomaly monitoring](architecture/anomaly_detection.md) uses earlier tournament weeks for retrospective comparisons. Inspect `monitoring.json` and `anomalies.json` for assessability, alert frequencies and agreement. No verified event labels exist. An alert is a review candidate.

## Compass and regression

Connect to `mongodb://127.0.0.1:27018/` and open `tcg_intelligence`. Copy the batch ID from `private-v1/publication.json`. Substitute the IDs below in Compass.

1. In `ingestion_runs` use `{"_id":"<batch-id>","status":"succeeded"}`.
2. In `tournament_observations` use `{"ingestion_batch_id":"<batch-id>","verification_status":"verified"}`. Copy an observation group’s `_id`. Tournament summaries are in `tournaments`.
3. Filter `standings` and `decks` with `{"observation_group_id":"<group-id>"}`. Copy a deck’s `_id`.
4. In `deck_cards` use `{"deck_id":"<deck-id>"}`. Add `set_code` and `collector_number` as exact strings to inspect a printing.

Run regression in a fresh shell with default synthetic settings.

```powershell
uv run --offline ruff check .
uv run --offline ruff format --check .
uv run --offline pytest -q
git diff --check
```
