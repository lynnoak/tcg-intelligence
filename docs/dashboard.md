# Local synthetic dashboard

**Phase 1.3** enables bounded private Portfolio v1 research under an explicit local policy. See the [execution, dashboard and real model guide](private_research.md). Earlier retention and synthetic results below describe their original scope.

Use Python 3.12, uv and the existing initialized project MongoDB service from the [README](../README.md). Run from the repository root. Generation requires a fresh directory. On this workspace the evidence and database already exist, so start with the features or Streamlit command.

```powershell
uv sync --locked
uv run --offline python -m tcg_intelligence.pipeline.dashboard_demo generate
uv run --offline python -m tcg_intelligence.pipeline.dashboard_demo ingest
uv run --offline python -m tcg_intelligence.pipeline.dashboard_demo features
uv run --offline streamlit run dashboard.py --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false
```

Open the loopback URL printed by Streamlit. Stop with Ctrl+C. Restart after a dataset change to clear cached snapshots. Run validation separately.

```powershell
uv run --offline ruff check .
uv run --offline ruff format --check .
uv run --offline pytest -q
git diff --check
```

## Phase 1.2 anomaly walkthrough

Use the existing fiction-2 database and Phase 1.1 artifacts. No regeneration, ingestion or forecast training is needed. The single explicit build projects features, scores both methods, attaches growth explanations, evaluates events and writes four JSON artifacts under the sibling fiction-2-anomalies directory. The dashboard reads those files without fitting models.

```powershell
uv run --offline python -m tcg_intelligence.ml.anomaly_build
uv run --offline streamlit run dashboard.py --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false --server.port 8512
```

1. Open Predictive Intelligence and choose [Anomaly Detection](screenshots/Anomaly.png). Inspect March 2, 2026 and F07. Switch from Median / MAD to Isolation Forest. Scores use different scales.
2. Review [KPI deviations and contributors](screenshots/AnomalyDetail.png). Compare changes against the prior week with changes against historical medians. Inspect F08 for a concentration signal missed by the forest.
3. Select January 5 for missing observations, January 12 for sparse coverage or February 23 for insufficient pooled history. No coverage failure is a business alert.
4. Compare [event outcomes](screenshots/AnomalyEvaluation.png) and common eligible samples. Expand weekly counts and separate stress tests. See [methodology and artifact schema](architecture/anomaly_detection.md).
5. The Forecast and Model Evaluation tabs retain the frozen forecasting methods. Select a target on Forecast before comparing errors in Model Evaluation.

## Phase 1.1 synthetic forecasting demonstration

Use the following sequence for a fresh fiction-2 installation after uv sync. Generation deliberately refuses to overwrite a populated directory. On an existing installation skip generation and ingestion when the verified batch is already present. The single explicit build trains, evaluates and writes next-week forecasts together.

```powershell
uv run --offline python -m tcg_intelligence.pipeline.dashboard_demo --fiction-2 generate
uv run --offline python -m tcg_intelligence.pipeline.dashboard_demo --fiction-2 ingest
uv run --offline python -m tcg_intelligence.pipeline.dashboard_demo --fiction-2 features
uv run --offline python -m tcg_intelligence.ml.build
uv run --offline streamlit run dashboard.py --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false --server.port 8511
```

The descriptive pages default to acquisition `20260406T000000Z-dab22026` in `tcg_intelligence_ingestion_test_dab22026`. Select the original acquisition for the earlier walkthrough below. The new synthetic workspace uses seed 2026, January 5 as the missing week, January 12 as the sparse week and February 2 as the F11 release. See [Set Intelligence](screenshots/Set2.png) and [Card Intelligence](screenshots/Card2.png).

Compare F07 between February 23 and March 2 for rising penetration and declining share. Open [Predictive Intelligence](screenshots/Forecast.png) and switch targets. Inspect the dashed April 6 forecast, then compare [development and final results](screenshots/Evaluation.png). All selected forecasts tie at zero growth. The alphabetical order conveys no priority. Expand weekly scores and coverage exclusions. This page always uses fiction-2 and requires only the verified files in the processed directory.

See the [forecasting contract](architecture/forecasting.md) for generation, timing, sample exclusions, model selection, metrics and artifact details.

## Original fiction-1 evidence and safety

The original acquisition is `20260406T000000Z-dab12026` in `tcg_intelligence_ingestion_test_dab12026`. The loader requires the project-owned local Docker service and a fresh or matching synthetic workspace marker. Replaying ingestion verifies the same batch. The two-deck regression fixture remains separate.

Generator fiction-1 uses seed 2026 and a mock HTTP transport. Fictional Standard online events cover January 5 through April 5, 2026 UTC. Each regular week has four tournaments with 42 standings each. January 26 has one sparse event. February 9 has none. Missing lists and 56-card invalid lists exercise the existing validation path. Valid lists have 60 cards. Gameplay legality and tournament completion remain unverified.

Under ignored `data/processed/portfolio/fiction-1/`, evidence contains the minimized manifest and observations. generator.json records configuration, events.json holds separate controlled annotations and weekly.json contains the [feature interface](architecture/set_level_machine_learning.md). The payload SHA-256 is `72dcc1409f64b96ec0b52fd87569e8986b30b257e47b46c32dc13ff1fe69ff3d`. The resulting batch is `portfolio-ingestion:v1:cddf26d0a22658d562bb973bd70513fac5d97c4ee085bde3409f7d5ac56ccb4d`. Only synthetic aggregates and screenshots are intended for demonstration.

## Interview walkthrough

1. Show the coverage panel. The 45 tournaments contain 1,890 retained standings, 1,764 available lists, 1,719 eligible decks and 103,140 attributed copies. Compare the sparse and missing weeks. Rates with no denominator are unavailable. Date inputs are inclusive and calendar buckets clip to the selected interval.
2. On [Set Intelligence](screenshots/Set.png), inspect penetration and usage-share rankings. Select F06 and compare March 9 with March 2 for the controlled rise. Inspect the [signed printing contributions](screenshots/Growth.png) and Other Cards. Compare F07 on March 16 for a drop and F08 from March 2 for a concentration shift. F11 first becomes available February 2. Switch to monthly view to compare aggregated periods.
3. On [Card Intelligence](screenshots/Card.png), filter F01 and collector 004. Inspect inclusion, copies, mean copies per including deck and the trend. Search exact source strings or sort table columns. Set, collector and Top N change displayed results only. The table export contains filtered aggregates and cohort context without player records.
4. Inspect the 156 weekly JSON rows. Contrast observed outcomes with prior-only lags. Discuss the limits of synthetic evidence and the two future set tasks. Select the fiction-2 cohort to continue to the forecasting walkthrough. Anomaly monitoring uses only fiction-2. Agent features remain deferred.
