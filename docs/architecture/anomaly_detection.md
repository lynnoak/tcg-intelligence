# Phase 1.2 • Synthetic set adoption monitoring

**Phase 1.3** enables bounded private Portfolio v1 research under an explicit local policy. See the [execution, dashboard and real model guide](../private_research.md). Earlier retention and synthetic results below describe their original scope.

The offline build assesses the 156 rows of the existing fiction-2 weekly_features export. It reads a verified published adoption snapshot for printing explanations. The monitoring grain is one source set per Monday UTC week. Current KPIs are available at assessment time after week close. The detector never sees a current observation in its own training or reference distribution. Timing is simulated and application to real data would require verified historical publication times and retention approval.

## Evidence and features

The input universe is fixed by the [weekly contract](set_level_machine_learning.md). Only C2-002 penetration, C2-001 share and ADOPT-02 within-set concentration are monitored. Current and previous values, medians and MADs are fractions. Signed movement and reference deviations are percentage points. Preserve source observation IDs, set code, availability, coverage, historical dates and count per metric.

Apply the same illustrative minimums as forecasting. Require two tournaments, 30 structurally eligible decks, 80% decklist availability and 80% eligibility among available lists. An empty week is missing. Otherwise require released availability before testing coverage. Preserve unknown or partial availability separately. Failed gates exclude rows from history and alerting. Preserve genuine zero values. Undefined concentration remains null. Adjacent movement requires an assessable value exactly seven days earlier. Never interpolate or jump over gaps.

## Frozen detection policy

**Median / MAD.** Use the preceding eight calendar weeks for that set with at least five valid observations per KPI. Compute median and median absolute deviation from that median. The signed modified z-score is (current − median) / (1.4826 × MAD). Zero MAD leaves a descriptive difference and an explicit per-KPI abstention. A KPI triggers at absolute z ≥ 3.5 and absolute deviation of at least 5 pp for penetration, 1 pp for share or 5 pp for concentration. A set triggers if any metric qualifies. Report the maximum supported absolute z as a diagnostic even if its movement misses the floor. If no KPI can be standardized, withhold the set assessment. Small nonzero spreads can inflate scores.

**Isolation Forest.** Use just three signed adjacent changes in the KPI order above. Differencing removes level differences between widely adopted and niche sets without estimating extra parameters. Include all complete earlier change rows, even those with no mature MAD reference. Require five distinct prior weeks and 50 pooled rows. Train one shared scikit-learn forest per assessed week with 100 trees, max_samples auto, contamination auto, one worker and seed 2026. No scaling, imputation or fit on the assessment week. Use negative score_samples so higher means more unusual. Require a strict exceedance of the 95th percentile of training scores and at least one adjacent change meeting the same absolute pp floor. The threshold is an in-sample heuristic. No fixed alert quota applies. Neither score is a probability or popularity index. KPI movements supply context for the forest without exact feature attribution.

The methods answer different questions. MAD can flag a level shift repeatedly. The forest evaluates the joint weekly movement. Agreement means both rules fired on the same row. Neither rule provides independent evidence about a real market.

## Chronological evaluation

Read events.json only after scoring. Count an exact source-set and week match as a hit. Misses require an assessable annotated row. A hit has zero week delay by definition. Later signals are unannotated, with no delayed credit or event-duration labels. The four controlled events are positive annotations. No verified negatives exist in the published data. Precision, F1 and a false-positive rate are therefore undefined. No thresholds were tuned against these results.

| Week starting in 2026 | MAD eligible | MAD alerts | Forest prior rows | Forest eligible | Forest alerts | Forest cutoff |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Jan 5 through Feb 16 | 0 | 0 | 0 to 34 | 0 | 0 | — |
| Feb 23 | 11 | 5 | 46 | 0 | 0 | — |
| Mar 2 | 11 | 5 | 58 | 12 | 1 | 0.61663 |
| Mar 9 | 12 | 3 | 70 | 12 | 0 | 0.63973 |
| Mar 16 | 12 | 1 | 82 | 12 | 0 | 0.63080 |
| Mar 23 | 12 | 1 | 94 | 12 | 0 | 0.59075 |
| Mar 30 | 12 | 0 | 106 | 12 | 0 | 0.56777 |

MAD assessed 70 rows, with 15 alerts including all four events. The forest assessed 60 rows, with one alert. Both methods excluded 12 missing rows, 11 under-covered rows and three pre-release rows. Overlapping quality issues use the gate precedence above. Historical evidence excluded 60 further MAD rows and 70 forest rows. F11 had insufficient MAD history until March 9.

| Controlled event | MAD | Forest |
| --- | --- | --- |
| Feb 23 F00 allocation increase | Share up | Excluded |
| Feb 23 F06 wider use | Penetration and share up | Excluded |
| Mar 2 F07 wider adoption and lower allocation | Penetration up, share down, concentration up | Hit |
| Mar 2 F08 concentration shift | Concentration up | Miss |

On 59 paired rows, MAD hit 2/2 events and flagged 8/57 unannotated observations. The forest hit 1/2 and flagged 0/57. The only agreement on an alert was F07. In the full MAD evaluation, 11/66 unannotated observations triggered. Seven were subsequent weeks for F00, F06, F07 or F08 following annotated shifts, including three further concentration signals for F08. The other four should be inspected without assuming ground truth. These samples cannot establish a preferred model.

**Separate sensitivity probes.** In memory, assess individual final-week feature vectors based on the immediately preceding eligible observation. Compare repeating it with joint increases or decreases of 20, 4 and 20 pp, clipped to valid bounds. These hypothetical per-set vectors do not represent a new coherent share distribution. Skip undefined inputs. The repeated controls triggered 0/12 for each method. Joint rises triggered 10/12 MAD and 12/12 forest alerts. Joint falls triggered 12/12 each. The probes check sensitivity only and do not enter the published data or primary metrics.

## Explanations and artifacts

For each signal with a nonzero adjacent share change, call explain_set_growth against the verified cohort. Require agreement with C2-001 to 1e-9 pp. Retain at most five signed terms, Other Cards, actual change, period denominators and evidence IDs. This decomposition is arithmetic. It does not explain causality or attribute forest scores to cards.

Use the [explicit build](../dashboard.md) to create a sibling directory at `data/processed/portfolio/fiction-2-anomalies/`. No MongoDB writes or saved executable models are required.

| File | Contract |
| --- | --- |
| anomaly_features.json | Ordered set-week rows with evidence gates, metrics, historical dates and three adjacent changes |
| anomaly_results.json | Same rows with two method decisions, thresholds, training counts and applicable signed growth explanations |
| anomaly_evaluation.json | Primary and paired summaries, event records, exclusions, weekly performance and separate sensitivity probes |
| anomaly_manifest.json | adoption-monitor-1 schema, dataset, acquisition and batch, score orientation, parameters, evaluation weeks, dependencies and SHA-256 digests of inputs and outputs |

The [read-only interface](ai_tool_contracts.md) verifies the forecasting manifest and anomaly digests before serving results. Hashes detect drift in trusted local files. They do not authenticate an untrusted source.
