# Read-only analytical contracts for future tool calling

These are Python interfaces for a future adapter. No LLM, Agent, retrieval or external action runs here. Scope the adapter to an approved acquisition and a verified local source. Preserve synthetic labeling, provider, game, batch and observation evidence. Do not accept client-supplied database names, paths, raw queries or player fields. Return bounded JSON, exact source strings and explicit nulls with reasons.

| Future request | Python entry point and inputs | Result and checks |
| --- | --- | --- |
| Card adoption | metrics.adoption.query_adoption with AdoptionQuery for C1-001, C1-002 or C1-003, dates, optional set and collector string, period and top N | Inclusion, copies or mean per including deck, denominator, sample, status, periods and evidence. Keep leading zeros. |
| Set adoption | Same query for C2-002, C2-001 or ADOPT-02 with optional source set | Penetration, share or concentration with KPI-specific denominators and evidence. Entity filters preserve the cohort. |
| Forecast | ml.artifacts.forecast_set_adoption(set_code, target) | Frozen fiction-2 one-week estimate for C2-001 or C2-002, latest value, change_pp, method, coverage, evaluation digest, timing and uncertainty status. No growth ranking from tied persistence. |
| Anomalies | ml.anomaly_artifacts.detect_set_anomalies with acquisition_id, set_code, week, method and status filters | One row per matching set, ISO Monday and method. Includes current values, previous week, reference weeks, signed changes, score, threshold, evidence gates, version, evaluation digest and applicable contributions. Restrict a future response to the requested set or week. |
| Explain growth | metrics.intelligence.explain_set_growth(snapshot, code, previous, current) with ordered ISO weekly or monthly starts | Actual C2-001 change, up to five signed printing contributions, residual, coverage, denominators and provenance. No causal inference. |

Supply the verified database, acquisition ID and matching portfolio coverage to query_adoption and adoption_snapshot. Build the untruncated growth snapshot internally. Date intervals are half-open in UTC and weeks start Monday. Display rates as percentages and differences in percentage points. Preserve unavailable metrics, distinguish missing data from measured zero and keep low coverage separate from adoption alerts. Scores have method-specific scales. Decline comparisons of raw scores between methods.

```python
from tcg_intelligence.ml.anomaly_artifacts import detect_set_anomalies
from tcg_intelligence.ml.artifacts import forecast_set_adoption

signals = detect_set_anomalies(
    acquisition_id="20260406T000000Z-dab22026",
    set_code="F07",
    week="2026-03-02",
    method="Median / MAD",
    status="adoption anomaly",
)
forecast = forecast_set_adoption("F07", "C2-001")
```

An empty filter result means no matching records. Invalid cohorts and incompatible artifacts must stop the response. Never trigger a rebuild on a read. Use the evaluation reference for claims about historical error or controlled detection. Unknown truth cannot establish precision. No current evidence supports sales, pricing or inventory recommendations.
