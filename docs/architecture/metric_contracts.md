# Metric calculation contracts

The registry describes calculations. Business prose, field mappings and dependency descriptions have no executable semantics. The fixed synthetic queries exercise seven definitions. A future deterministic tool accepts a canonical ID, selected cohort, approved dimensions and approved filters. It must return canonical ID, scoped cohort and window, dimensions, applied filters, numerator, denominator, value, unit, coverage counts, evidence references, warnings and availability status. See the typed `Result` in the metrics package and the generated MVP contracts.

| Status | Result treatment |
| --- | --- |
| available | Return the value, including a confirmed zero |
| empty_cohort | Return null when no eligible observations are selected |
| zero_denominator | Return null when an eligible parent cohort has an undefined ratio |
| missing_data | Return null if required evidence is absent |
| unsupported_dimension | Return null and disclose permitted options |
| access_restricted | Return null and state the documented access blocker |
| unimplemented | Return null and identify the calculation awaiting implementation |

Use one verified observation group from a succeeded ingestion batch per tournament. Respect explicit acquisition, observation or as-of selection. Join by group and normalized standing/deck relations. Read tournament metadata from the embedded observation snapshot. Unknown event completion is retained. Final performance uses independent completion evidence and rank eligibility. A deck can meet the size check while legality remains unknown. Available-list coverage includes missing lists in the standing denominator. Composition measures use eligible decks and disclosed identity and quantity coverage. Coverage thresholds remain unapproved.

## Synthetic calculation validation

The fixture creates three acquisitions of two events, with two published batches and a third batch stopped before publication. The default selector returns two groups from the latest published acquisition. The older acquisition can be selected explicitly. The unpublished groups stay invisible. The selected events have unknown completion. The online event has two available lists over two standings, and the in-person event has zero over two. Null placements are included for observed scope. Duplicate entries of a single printing contribute one including deck and both quantities. A second printing with the same label retains its own identity.

| Metric | Hand-checked | Python | MongoDB |
| --- | ---: | ---: | ---: |
| B1-001 Tournament Volume | 2 | 2 | 2 |
| B1-002 Total Participation | 4 | 4 | 4 |
| C8-001 Decklist Coverage | 2/4 | 2/4 | 2/4 |
| C1-001 Card Inclusion Rate | 1/2 | 1/2 | 1/2 |
| C1-002 Total Copies Used | 6 | 6 | 6 |
| C2-001 Set Usage Share | 10/120 | 10/120 | 10/120 |
| C2-002 Set Penetration Rate | 1/2 | 1/2 | 1/2 |

The final integration ran in `tcg_intelligence_ingestion_test_e06813fc`. It distinguishes empty selection, the in-person inclusion ratio with zero eligible decks, and in-person decklist coverage of 0/2. Main collection names and counts matched before and after the integration. All seven phase collections in the main database were empty.

A future analyst would resolve the user's question to a canonical ID, retrieve its original definition, check evidence and permissions, select an approved fixed query handler, and report denominators, coverage and limitations. Unavailable results should list blocking requirements. The registry contains no arbitrary query text. [Registry design](../business/kpi_registry.md) · [Observation publication](ingestion_design.md)
