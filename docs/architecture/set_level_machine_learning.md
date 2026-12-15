# Expansion-set adoption design

## Decision and scope

Distributors and wholesalers can review which expansions are gaining representation in observed Standard online decks, whether usage is concentrated, and which printings account for a change. No sales or stock inference follows. The only approved ML tasks are one-week set forecasting and set anomaly detection. The implemented growth decomposition is arithmetic. Card ML, clustering, associations, embeddings, recommendations, financial and inventory models, deep learning, reinforcement learning and automated retraining are outside scope. Four further adoption metrics remain deferred. Phase 1.1 fits Ridge only on fictional observations.

Keep [Portfolio Dataset v1](portfolio_dataset_v1.md) fixed at 13 complete Monday UTC weeks, five tournament candidates per week, 65 overall, at most 64 retained standings per event and 4,160 deck observations, seed 2026 and 200 attempts. Preserve the existing source and catalog controls. H1 stays separate. Synthetic observations demonstrate software behavior only.

## Weekly feature contract

Use `metrics.adoption.adoption_snapshot` with an AdoptionQuery for whole weeks, acquisition ID and verified portfolio coverage. Pass that snapshot and a predeclared mapping of source codes to verified release dates (or None) to `metrics.intelligence.weekly_features`. The [demo command](../dashboard.md) writes a JSON array ordered by week then source set. Identity is provider, game, acquisition, set_code and start. No derived MongoDB collection is needed.

- start and end_exclusive delimit one Monday UTC week. as_of_exclusive is midnight at its start. availability distinguishes released, pre-release, partial release week and unknown. No catalog names are assumed.
- observed holds outcomes and diagnostics. C2-002 divides including decks by set-assessable decks. C2-001 divides attributed set copies by all known-set copies. ADOPT-02 measures the top five printings within the set. See the [denominator contract](card_adoption_bootstrap.md). Rates are fractions. A measured absence with a valid denominator is zero. Undefined fractions are null, including concentration with no assessable copies. Pre-release outcomes are masked.
- observed also records events, standings, available lists, eligible and set-assessable decks, known set copies, decklist coverage (available / retained) and structural coverage (eligible / available). Use the minimized evidence inventory for availability because invalid lists lose their contents. Proposed demonstration thresholds require two events, 30 eligible decks and both coverage fractions at least 80%. No events means missing. Smaller samples are insufficient. Keep the descriptive values visible but exclude those weeks from predictors.
- Only features contains predictors. For each KPI and both coverage fractions, lags are t−1, t−2 and t−3, change is lag one minus lag two, mean3 and volatility3 are the mean and population standard deviation of three complete prior values. Missing slots stay null. Never interpolate, backfill, skip calendar gaps or substitute zero. Unknown or partial availability cannot qualify for training.
- evidence lists observation groups, acquisitions and ingestion batches. cohort records filters, scope and generator provenance. Exclude these, observed, event annotations and the target-week quality flag from predictors. Synthetic timing simulates prior-week information available by the following Monday. The retrospective acquisition itself occurred after the window. For other snapshots a whole prior bucket is withheld unless every observation timestamp precedes the cutoff. For real backtests reconstruct each origin with the selector as_of strictly before Monday and verify publication and release knowledge at that time. Abstain where historical availability cannot be proved. Never derive the set universe from future appearances.

## A. One-week forecasting

Fit one shared model across eligible sets per target, separately for penetration and usage share. Benchmark Last Value and the trailing three-week Moving Average. Evaluate Ridge Regression first. Consider HistGradientBoostingRegressor only with adequate independent weeks and stable fold sizes. No composite score. Clip penetration to [0,1]. For a complete distribution normalize nonnegative share predictions to sum to one, withhold an all-zero vector and never renormalize a partial display. Evaluate the same constraints used for reporting.

The [Phase 1.1 forecasting contract and results](forecasting.md) implement the following protocol.

1. Reserve the final two whole weeks untouched for final evaluation. Walk forward on earlier weeks with expanding training windows. Hold out every set in the test week together. Fit scaling, imputation if reviewed, eligibility, feature selection and tuning within past folds only. No target-week participation signal. Use future outcomes solely for scoring once observed.
2. Require three consecutive eligible lags for common comparisons. Require three labeled training weeks and 30 complete set-week examples per target before fitting Ridge. Require at least three validation origins for model selection. Report insufficient evidence when unsupported. All methods use the same complete predictor rows. Keep a baseline unless ML improves validation MAE consistently without material RMSE deterioration.
3. For each target report MAE and RMSE in percentage points, evaluated weeks, distinct sets, training rows, scored rows and exclusions. Compare predicted and actual changes to the latest observation. Classify absolute movement at most 0.5 pp as stable and score three-way directional agreement. For at least six comparable sets with three positive movers report top-three growth overlap divided by three, breaking ties by code. Report performance per origin and across origins.

Thirteen weeks give few independent splits even with many set rows. The archived fiction-1 generator places exactly twelve copies of each included set in a valid deck. Its share therefore equals penetration divided by five. This artificial relationship cannot validate separate real-world target dynamics.

## B. Set anomaly detection

[Phase 1.2 implementation and results](anomaly_detection.md) complete the second task. Median / MAD measures single-KPI deviations using five or more prior valid observations within eight weeks. Isolation Forest compares adjacent changes across all three KPIs after five historical weeks and 50 pooled examples. Keep both views. The small number of annotated events cannot establish a preferred detector.

The frozen forecast evaluation is unchanged. Level accuracy answers how close forecasts were to observed rates. Directional accuracy answers whether changes were correctly classified as rising, falling or stable. Last Value minimized development MAE for both KPIs. It predicted stability for every set and supplies no actionable growth ordering. The moving average correctly classified direction more often on the two final weeks. No holdout result changed the selected method.

## Deterministic growth and future interfaces

[Top-5 growth](card_adoption_bootstrap.md#top-5-growth-contributors) is available in Set Intelligence. Predictive Intelligence displays separate verified fiction-2 forecast and anomaly snapshots. The [tool contracts](ai_tool_contracts.md) describe their public interfaces. AI Analyst remains deferred. Future read-only tools should return structured results with provider, game, set, cohort, coverage, evidence IDs, version and status.

| Interface | Additional fields |
| --- | --- |
| forecast_set_adoption() | target metric, origin, target week, latest value, prediction, change_pp, selected baseline or model, evaluation reference, uncertainty interval or reason unavailable |
| detect_set_anomalies() | observation week, KPI values, historical window and references, score, signed direction, contributing deviations, data quality, method version |
| explain_set_growth() | two period boundaries, shares, denominators, signed contributors, other_pp, change_pp and provenance |

Persist future artifacts locally with a versioned manifest recording task, target, feature schema and order, cohort and input hashes, fit cutoff, folds, model parameters, preprocessing state, seed, library lock hash, output constraints, evaluation report and artifact checksum. Reject incompatible schemas or origins. Unsupported outputs carry null estimates and an explicit insufficient-evidence reason. The current build uses scikit-learn and stores predictions without serialized estimators.
