# H1 business requirements gap analysis

The assessment uses previously verified local evidence for acquisition `20261210T142049Z-f8e714e7`, normalization `limitless-normalization/1` execution `20261211T141902Z-9fb76d59`, and profiling execution `20261211T123456Z-8bbdaf00`. It covers a bounded accessible sample from one provider acquisition. It does not estimate global competition, consumer purchases or sales. [Profiling evidence](../data_sources/limitless_data_quality.md) · [Normalization evidence](../architecture/normalization_design.md) · [Database evidence](../architecture/database_validation.md)

| Dataset | KPIs | Structurally mapped | Semantics supported in scope | H1 exploratory | H1 blocked |
| --- | ---: | ---: | ---: | ---: | ---: |
| B Tournament Intelligence | 62 | 35 | 47 | 19 | 43 |
| C Card & Market Intelligence | 86 | 36 | 64 | 17 | 69 |
| Total | 148 | 71 | 111 | 36 | 112 |

Original priorities are 46 P0, 60 P1, 33 P2 and 9 P3. Structural readiness concerns the implemented data contract. Semantic readiness concerns whether H1 field meaning can support the canonical formula. Coverage distinguishes bounded sample, partial population and insufficient evidence. The overall coverage distribution is 14 bounded, 26 partial and 108 insufficient. Analytical readiness considers the canonical prerequisites within the H1 offline scope. Access readiness is 74 bounded local analysis, 56 external sources required and 18 additional permission required. Of 148 definitions, 7 have synthetic reference evidence. Original implementation states remain intact.

The dependency matrix shows **36 KPIs with one H1 computation blocker and 76 with multiple**. Real database retention is tracked separately for all 131 tournament-dependent KPIs. The other 17 require external data. The following counts overlap.

| Missing requirement | Affected computation | Sole H1 blocker |
| --- | ---: | ---: |
| Comparable historical coverage | 64 | 17 |
| Authoritative card catalog | 45 | 2 |
| Canonical printing mapping | 32 | 0 |
| Marketplace product mapping | 31 | 0 |
| Comparable price observations | 31 | 0 |
| Release and legality dates | 26 | 0 |
| Verified completed-event results | 21 | 10 |
| Definition or eligibility review | 18 | 4 |
| Stable player identity | 13 | 0 |
| Player-data permission | 13 | 0 |
| Canonical gameplay mapping | 6 | 0 |
| Authorized commercial evidence | 5 | 0 |
| Geography | 4 | 3 |
| Match or pairing facts | 4 | 0 |

## Dataset B

Ten events have observed mode, format, schedule and reported participant-count evidence. Seven are online and three in person. The 479 reported participants and 479 observed standings reconcile numerically. A reported participant-event, a standing row and a distinct authorized player identity remain different measures. No stable player key is available in normalized H1. Use provider-scoped organizers and observed source archetypes with classification coverage, which was 454 of 479 across all standings. Placement was explicitly null for 24 standings. Completion was unknown for all ten events. Final rank, wins and conversion require suitable verified outcomes and rank policies. Counters also require match-result semantics, including byes and double losses. Matchups require authorized match facts. Tournament geography was unavailable and player geography cannot substitute for it. Retention and release comparisons need comparable windows.

## Dataset C

Of 479 standings, 446 disclose available decklists and 33 lack them. Coverage was 446/446 online and 0/33 in person, and 446/472 for Standard and 0/7 for Gym Leader Challenge. The missingness mechanism is unknown. All 446 available decks passed the applicable 60-card quantity check. Legality remains unknown. The 11,325 entries carried usable set codes and source printing evidence for 525 source identities. Same-name printings can differ, and a source printing or set code has a provider/game scope. Use the eligible deck or eligible quantity denominator defined by each metric. Full set utilization requires an authoritative eligible catalog. Competitive adoption is a composition proxy. Marketplace mappings and comparable authorized quotes are separate prerequisites for acquisition cost, affordability and price metrics.

## Acquisition and enrichment order

Resolve storage rights and completion evidence before real database analytics or final-rank claims. Use H2, the pilot of up to 300 accessible entries, to measure coverage by mode, format and time and assess metadata and match availability. H3 remains conditional historical coverage across multiple release cycles. Pursue authorized catalog, release and legality data and validate scoped identity mappings before attempting utilization, lifecycle and price joins. Verify price provider and commercial access separately, and approve a privacy policy before stable player matching. Resolving one item in a multi-blocker metric leaves its other requirements open.
