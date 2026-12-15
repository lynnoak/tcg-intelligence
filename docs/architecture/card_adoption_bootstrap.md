# Card adoption analytics bootstrap

For the published Top-64 portfolio fixture, use the [delivery validation commands and result examples](portfolio_delivery_validation.md#dashboard-data-contract-and-result-examples).

Phase 0.2.5 implements six production calculations over the existing published MongoDB observations. The live validation used the retained synthetic pipeline database `tcg_intelligence_ingestion_test_8c25b4eb`. The real-data retention gate remains closed. The supported CLI accepts only a guarded local synthetic target and checks its ownership marker.

## Cohort and formulas

Use the latest verified observation group from a succeeded batch per tournament. The library accepts an optional observation as-of timestamp. Apply the half-open UTC scheduled-date range and game, format and mode filters to the selected snapshots. Weeks begin Monday, and month buckets use calendar months. Endpoint buckets are clipped to the requested dates. Weekly and monthly cohorts share the same selection policy. The analytical records omit player identity and use observed deck composition with completion status preserved.

An eligible deck belongs to a standing with a present list. It must be structurally valid, quantity-complete and expected-size, with positive valid entry quantities that reconcile to its expected size. Complete printing attribution requires known source set and collector strings on every entry. Complete set attribution requires known set codes on every entry. Source printing identity uses exact strings scoped to the provider and game.

| Metric | Numerator | Denominator |
| --- | --- | --- |
| C1-001 Card Inclusion Rate | Distinct eligible printing-assessable decks containing the printing | All eligible printing-assessable decks |
| C1-002 Total Copies Used | Sum valid quantities of the printing in that cohort | None |
| C1-003 Mean Copies per Including Deck | C1-002 copies | Distinct eligible printing-assessable decks containing the printing |
| C2-002 Set Penetration Rate | Distinct eligible set-assessable decks containing the set | All eligible set-assessable decks |
| C2-001 Set Usage Share | Copies with the requested set code in eligible decks | All eligible copies with known set attribution |
| ADOPT-02 Top-5 Card Concentration | Sum valid quantities for up to five most-used distinct printings in the set | All eligible copies in the set with assessable printing identity |

ADOPT-02 remains a proposed active-product definition outside the historical canonical registry. Ties use the exact collector string within the set. Duplicate entry quantities add to copies while deck membership is counted once. A deck can contribute to multiple set penetration values. Shares of known set quantities across all sets sum to one before applying top-N.

Identity filters narrow result rows and retain the full cohort denominator. Results can include a confirmed zero for an explicitly requested absent printing with an eligible cohort. Empty applicable cohorts and zero denominators return null values. Each period reports the observation window, event/standing/deck counts, decklist and attribution coverage, completion breakdown, and published group, batch and acquisition evidence. Output includes warnings about representativeness and interpretation. Neither TCGdex records nor catalog match status are queried.

## Reproduce the synthetic validation

Use the guarded local environment and existing published synthetic fixture. To query a newly created synthetic fixture, follow the [pipeline guide](pipeline_design.md) and substitute its database name.

```powershell
$cohort = @('--synthetic-database','tcg_intelligence_ingestion_test_8c25b4eb',
            '--start','2026-01-01','--end','2026-01-16','--mode','all','--top','10')
foreach ($metric in 'C1-001','C1-002','C1-003','C2-002','C2-001','ADOPT-02') {
    uv run --offline python scripts/query_card_adoption.py @cohort --metric $metric
}
uv run --offline python scripts/query_card_adoption.py @cohort --metric C1-001 --period week --set-code TEST --collector-number 001
uv run --offline python scripts/query_card_adoption.py @cohort --metric C2-002 --period month --set-code TEST
```

Independent Python references and hand counts agree with the production results. For TEST printing 001, inclusion was 1/2, usage was 6 copies, and mean copies per including deck was 6/1. TEST penetration was 1/2, copy share was 10/120, and top-five concentration was 10/10. The full synthetic cohort had two events, four standings, two available and eligible decks, and unknown event completion. Six physically stored groups yielded two current published groups. The older cohort and its missing lists were still accessible through as-of selection. A confirmed zero in the first week and null values in empty weeks were verified.

## Active acquisition scope

Portfolio Dataset v1 supersedes the earlier H2-mini plan. It uses thirteen complete UTC weeks, at most five candidates per week and explicit unique Top-64 placements. Phase 0.2.5 made no live data API calls and acquired no H2 records. Keep the synthetic results as historical validation of the six formulas. [Portfolio configuration, commands and storage gate](portfolio_dataset_v1.md)

## Top-5 growth contributors

Use one untruncated adoption snapshot for a named cohort. Supply two ordered ISO period starts within its weekly or calendar-month buckets. The query inherits game, format, mode, scheduled dates, observation cutoff and portfolio verification. Result filters never change the sample.

```python
from tcg_intelligence.metrics.intelligence import explain_set_growth
from tcg_intelligence.pipeline.dashboard_demo import START, END, load_snapshot

# Within the verified database context, using the verified synthetic batch.
snapshot = load_snapshot(main_db, batch, "week", START, END)
result = explain_set_growth(snapshot, "F06", "2026-03-02", "2026-03-09")
```

For each exact printing in either period, aggregate duplicate quantities and subtract its previous fraction of all known-set copies from its current fraction. Multiply by 100 for percentage points. Treat an absent printing as zero only if both C2-001 denominators are positive. Otherwise return undefined with null change and residual. Rank by absolute cross-product difference, then exact collector string ascending. Retain up to five signed terms. Other Cards equals the C2-001 change less their sum, including any set-attributed copies without collector identity. The bounded selection reuses in-memory counts without storing a contribution table.

This arithmetic explains observed share movement without causal inference. ADOPT-02 measures concentration within one set in one period. Overlapping deck memberships prevent additive decomposition of penetration.
