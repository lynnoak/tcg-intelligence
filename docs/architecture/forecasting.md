# Phase 1.1 • One-week set forecasting

**Phase 1.3** enables bounded private Portfolio v1 research under an explicit local policy. See the [execution, dashboard and real model guide](../private_research.md). Earlier retention and synthetic results below describe their original scope.

This is a synthetic engineering demonstration. See [commands and screenshots](../dashboard.md) and the [weekly KPI contract](set_level_machine_learning.md). No performance claim extends to real Pokémon decks or demand.

## Fiction-2

The existing mocked HTTP acquisition, minimization, structural validation, guarded ingestion, published observation selector and weekly_features calculation remain authoritative. Fiction-1 is unchanged on disk and in MongoDB. The second version has its own acquisition and database. It draws five distinct sets without replacement using weekly adoption weights, reserves one four-copy slot per set, then distributes ten more slots according to conditional allocation weights and pool caps. Finally it samples unique printings per included set. F01 always has four available printings. F08 narrows from sixteen to six in week index eight. No outcome table or fitted model drives generation. A structural check does not establish gameplay legality.

Seed 2026 generated 45 online events, 1,890 retained standings, 126 missing lists, 45 invalid lists and 1,719 eligible 60-copy decks. Of 8,595 included deck-set pairs, 1,333 have four copies, 2,116 eight, 2,238 twelve, 1,623 sixteen, 696 twenty and 589 twenty-four. Across 130 released, sufficient set-weeks, Pearson correlation of penetration and share is 0.7753. The four pre-release rows include two in low-coverage weeks.

| Set | Weeks starting in 2026 | Penetration | Share | Interpretation |
| --- | --- | --- | --- | --- |
| F00 | Feb 16 to Feb 23 | 60.26% to 57.69% | 9.74% to 18.38% | Higher conditional weight with broadly stable membership |
| F06 | Feb 16 to Feb 23 | 22.44% to 76.28% | 4.44% to 14.02% | Joint rise |
| F07 | Feb 23 to Mar 2 | 29.49% to 67.31% | 8.25% to 5.09% | Wider membership with fewer copies |
| F08 | Feb 23 to Mar 2 | 53.21% to 50.00% | 9.91% to 10.47% | Concentration rose from 38.79% to 85.71% |

## Feature and timing contract

Schema set-week-1 uses Monday UTC dates, fractions and one calendar week of horizon. The forecast origin is the exclusive midnight boundary after the origin week. Synthetic information is assumed available just before that boundary. Actual acquisition was retrospective. The build rejects other timing modes. Reconstruct point-in-time publication and eligibility before any use on independently authorized real evidence.

The six predictors in order are C2-002 lag one, lag two and trailing three-week mean, C2-001 lag one and trailing three-week mean, and ADOPT-02 lag one. The two labels are separate. No counts, metadata, event labels, generator parameters or future outcomes enter the feature matrix. A predeclared universe includes F11 with a February 2 release. Unavailable weeks stay on the grid. Observed zeros remain valid. Missing or undefined inputs, unknown release availability, partial or pre-release weeks and stale history prevent issuance. A target outcome is eligible to score or train only after it becomes available.

Require two tournaments, 30 eligible decks, 80% availability and 80% structural eligibility per historical week. January 5 is missing and January 12 has one event and three eligible decks. Among 156 historical rows, four are excluded first for pre-release, 33 for a missing or inadequate previous week and 25 for incomplete inputs. That leaves 94 complete labeled rows. All methods use the same common history, including exactly three consecutive sufficient weeks. Last Value uses lag one, and Moving Average uses the three calendar lags. Neither reaches across a gap.

## Walk-forward protocol and selection

Each Monday holds out all sets together. The initial historical window runs from January 5 through March 1. Its usable labeled weeks start February 9, 16 and 23 with 11, 11 and 12 rows. We chose a three-week training floor in place of the provisional four-week floor before evaluation to retain three development origins. Ridge also requires 30 rows. The short record does not justify gradient boosting or a parameter search.

Fit a separate pooled StandardScaler and Ridge pipeline for each target at each origin, using only earlier complete labeled rows. Alpha is 1 with deterministic SVD. Clip all predictions to [0,1]. For the complete declared set universe, divide each clipped share by the predicted sum. Withhold an all-zero complete distribution. Never rescale a subset. Score the resulting predictions on the intersection of available methods and observed labels.

Development target weeks start March 2, 9 and 16 with 34, 46 and 58 prior rows. Select the lower MAE baseline separately per KPI, breaking ties in favor of Last Value. Ridge must reduce MAE at least 5%, win two of three weekly MAEs and avoid higher RMSE. Require three comparable development weeks or abstain. Freeze selection before March 23 and 30 holdouts with 70 and 82 prior rows. The latter fit may use the now observed March 23 labels. The April 6 forecast has 94 prior rows. Baselines require no fitted parameters.

Errors are forecast minus actual in percentage points. MAE averages absolute errors and RMSE takes the square root of mean squared errors over paired rows. Gain is Last Value MAE minus method MAE. Compare changes against lag one. Within ±0.5 pp counts as stable. Direction measures exact three-class agreement. For six or more sets with at least three realized increases, average weekly overlap of the top three predicted and actual changes divided by three. Rank descending after rounding fractional changes to 12 decimals and break ties by source code. Last Value ties everywhere, making its overlap an artifact of ordering.

## Results

All three methods furnished 36/36 development and 24/24 final predictions per KPI across twelve sets. Ridge won zero development weeks against Last Value for either target. Last Value was selected twice. Two holdout weeks cannot establish statistical significance. The selected method gives no growth ranking. Uncertainty remains unquantified.

| Target | Period | Method | Prior rows | Rows | MAE pp | RMSE pp | Gain pp | Direction | Top 3 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| C2-001 | development | Last Value | 34-58 | 36 | 0.867 | 1.140 | 0.000 | 38.9% | 55.6% |
| C2-001 | development | Three-week Moving Average | 34-58 | 36 | 1.505 | 2.177 | -0.639 | 25.0% | 22.2% |
| C2-001 | development | Ridge | 34-58 | 36 | 1.543 | 2.244 | -0.676 | 33.3% | 33.3% |
| C2-001 | 2026-03-02 | Last Value | 34 | 12 | 1.047 | 1.406 | 0.000 | 33.3% | 66.7% |
| C2-001 | 2026-03-02 | Three-week Moving Average | 34 | 12 | 2.559 | 3.325 | -1.512 | 16.7% | 33.3% |
| C2-001 | 2026-03-02 | Ridge | 34 | 12 | 2.328 | 3.033 | -1.281 | 33.3% | 33.3% |
| C2-001 | 2026-03-09 | Last Value | 46 | 12 | 0.684 | 0.945 | 0.000 | 50.0% | 66.7% |
| C2-001 | 2026-03-09 | Three-week Moving Average | 46 | 12 | 1.130 | 1.453 | -0.446 | 25.0% | 0.0% |
| C2-001 | 2026-03-09 | Ridge | 46 | 12 | 0.823 | 1.067 | -0.139 | 50.0% | 33.3% |
| C2-001 | 2026-03-16 | Last Value | 58 | 12 | 0.869 | 1.015 | 0.000 | 33.3% | 33.3% |
| C2-001 | 2026-03-16 | Three-week Moving Average | 58 | 12 | 0.826 | 1.022 | 0.043 | 33.3% | 33.3% |
| C2-001 | 2026-03-16 | Ridge | 58 | 12 | 1.478 | 2.184 | -0.609 | 16.7% | 33.3% |
| C2-001 | final | Last Value | 70-82 | 24 | 0.905 | 1.105 | 0.000 | 37.5% | 33.3% |
| C2-001 | final | Three-week Moving Average | 70-82 | 24 | 0.957 | 1.252 | -0.052 | 58.3% | 33.3% |
| C2-001 | final | Ridge | 70-82 | 24 | 1.069 | 1.379 | -0.164 | 33.3% | 0.0% |
| C2-001 | 2026-03-23 | Last Value | 70 | 12 | 0.805 | 0.954 | 0.000 | 41.7% | 33.3% |
| C2-001 | 2026-03-23 | Three-week Moving Average | 70 | 12 | 1.033 | 1.297 | -0.228 | 41.7% | 0.0% |
| C2-001 | 2026-03-23 | Ridge | 70 | 12 | 1.116 | 1.543 | -0.311 | 33.3% | 0.0% |
| C2-001 | 2026-03-30 | Last Value | 82 | 12 | 1.004 | 1.239 | 0.000 | 33.3% | 33.3% |
| C2-001 | 2026-03-30 | Three-week Moving Average | 82 | 12 | 0.881 | 1.205 | 0.123 | 75.0% | 66.7% |
| C2-001 | 2026-03-30 | Ridge | 82 | 12 | 1.022 | 1.191 | -0.017 | 33.3% | 0.0% |
| C2-002 | development | Last Value | 34-58 | 36 | 4.736 | 7.712 | 0.000 | 0.0% | 44.4% |
| C2-002 | development | Three-week Moving Average | 34-58 | 36 | 7.657 | 10.903 | -2.920 | 44.4% | 22.2% |
| C2-002 | development | Ridge | 34-58 | 36 | 7.250 | 10.789 | -2.514 | 41.7% | 0.0% |
| C2-002 | 2026-03-02 | Last Value | 34 | 12 | 6.624 | 11.736 | 0.000 | 0.0% | 33.3% |
| C2-002 | 2026-03-02 | Three-week Moving Average | 34 | 12 | 11.147 | 15.071 | -4.523 | 25.0% | 0.0% |
| C2-002 | 2026-03-02 | Ridge | 34 | 12 | 11.677 | 16.528 | -5.053 | 41.7% | 0.0% |
| C2-002 | 2026-03-09 | Last Value | 46 | 12 | 2.778 | 3.501 | 0.000 | 0.0% | 66.7% |
| C2-002 | 2026-03-09 | Three-week Moving Average | 46 | 12 | 7.087 | 9.845 | -4.309 | 50.0% | 0.0% |
| C2-002 | 2026-03-09 | Ridge | 46 | 12 | 5.068 | 6.649 | -2.290 | 25.0% | 0.0% |
| C2-002 | 2026-03-16 | Last Value | 58 | 12 | 4.808 | 5.331 | 0.000 | 0.0% | 33.3% |
| C2-002 | 2026-03-16 | Three-week Moving Average | 58 | 12 | 4.736 | 5.708 | 0.071 | 58.3% | 66.7% |
| C2-002 | 2026-03-16 | Ridge | 58 | 12 | 5.007 | 5.642 | -0.199 | 58.3% | 0.0% |
| C2-002 | final | Last Value | 70-82 | 24 | 4.167 | 4.948 | 0.000 | 8.3% | 33.3% |
| C2-002 | final | Three-week Moving Average | 70-82 | 24 | 4.238 | 5.379 | -0.071 | 58.3% | 33.3% |
| C2-002 | final | Ridge | 70-82 | 24 | 4.415 | 5.500 | -0.248 | 29.2% | 0.0% |
| C2-002 | 2026-03-23 | Last Value | 70 | 12 | 3.953 | 5.007 | 0.000 | 8.3% | 33.3% |
| C2-002 | 2026-03-23 | Three-week Moving Average | 70 | 12 | 4.772 | 5.613 | -0.819 | 50.0% | 0.0% |
| C2-002 | 2026-03-23 | Ridge | 70 | 12 | 4.221 | 5.700 | -0.268 | 33.3% | 0.0% |
| C2-002 | 2026-03-30 | Last Value | 82 | 12 | 4.380 | 4.889 | 0.000 | 8.3% | 33.3% |
| C2-002 | 2026-03-30 | Three-week Moving Average | 82 | 12 | 3.704 | 5.134 | 0.677 | 66.7% | 66.7% |
| C2-002 | 2026-03-30 | Ridge | 82 | 12 | 4.609 | 5.292 | -0.229 | 25.0% | 0.0% |

## Local artifact contract

The Git-ignored directory `data/processed/portfolio/fiction-2/` holds minimized evidence, generator.json and events.json separately. weekly.json contains the 156 KPI rows and group provenance. features.json contains 168 projected rows including twelve unlabeled future rows. evaluation.json records per-origin predictions, summary metrics and selection reasons. forecasts.json contains 24 structured results. model_manifest.json records cohort, evidence and artifact hashes, ordered fields, dependency versions, lock hash, fit policy, cutoff and selected methods. Rebuild explicitly after a source or configuration change. No persisted estimator or executable deserialization is necessary. A hash mismatch blocks the dashboard.

```python
from tcg_intelligence.ml.artifacts import forecast_set_adoption

forecast = forecast_set_adoption("F07", "C2-001")
```

The result contains version, dataset, acquisition and batch identity, source and evaluation digests, code, target, origin week, exclusive forecast origin, target week, latest value, estimate and change_pp, method, coverage, training count, distribution scope, status, reason and uncertainty. Unsupported estimates remain null.
