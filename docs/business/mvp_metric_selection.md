# First analytics MVP selection

These 15 existing P0 choices cover event capacity and segmentation, observed archetype composition, decklist coverage, and scoped printing and set adoption. All are exploratory under the H1 assessment. Real H1 database execution is blocked pending retention permission. The [machine-readable MVP contracts](../../configs/metrics/mvp_selection.json) specify grain, numerator, denominator, unit, dimensions, filter names, window, dashboard use and validation plan. The generated registry attaches source references, required field paths and joins, business questions, and eligibility to each.

| Canonical KPI | Measure | Phase validation |
| --- | --- | --- |
| B1-001 | Tournament Volume | Synthetic Python and MongoDB |
| B1-002 | Total Participation | Synthetic Python and MongoDB |
| B1-003 | Average Tournament Size | Definition reconciled |
| B1-004 | Median Tournament Size | Definition reconciled |
| B3-001 | Events by Format | Definition reconciled |
| B3-004 | Online and In-Person Event Share | Definition reconciled |
| B3-005 | Participation by Event Mode | Definition reconciled |
| B4-002 | Overall Meta Share | Definition reconciled |
| C1-001 | Card Inclusion Rate | Synthetic Python and MongoDB |
| C1-002 | Total Copies Used | Synthetic Python and MongoDB |
| C1-003 | Average Copies per Including Deck | Definition reconciled |
| C1-004 | Average Copies per Eligible Deck | Definition reconciled |
| C2-001 | Set Usage Share | Synthetic Python and MongoDB |
| C2-002 | Set Penetration Rate | Synthetic Python and MongoDB |
| C8-001 | Decklist Coverage | Synthetic Python and MongoDB |

The capacity measures intentionally use reported participant counts, with valid-count coverage. Archetype share uses eligible classified standings and discloses the unclassified population. Printing usage uses scoped source-printing identity as the catalog permits. The set measures distinguish copy share from reach across decks. Decklist coverage includes eligible standing rows without decks and supports the all-standing observed view. A ranked breakdown is conditional on the ranked cohort's eligibility and finality policy. No final-results KPI was replaced by an observed-rank proxy.

Future dashboards can use each metric's declared view and show its cohort and exclusions. A future analyst can retrieve its business question and contract, check the evidence and permission status, select a separately approved query tool, and explain the result or blocking requirements. [Metric contract](../architecture/metric_contracts.md)
