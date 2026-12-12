# Data quality and analytical eligibility

Keep source snapshots and preserve absent, explicitly null, invalid and inapplicable states. Use versioned metric-specific cohorts. Publish provider, game, format, mode, period, eligibility policy, latest observation, count excluded by reason and denominator. Low support, incomplete windows or unresolved ambiguity make a result provisional or undefined. Avoid inventing empirical thresholds.

| Quality measure | Diagnostic and affected scope |
| --- | --- |
| Tournament metadata coverage | Non-null valid values / applicable event records per field. Applies to all B/C joins and tournament breakdowns. |
| Completion-status verification coverage | Events with independently evidenced status / events assessed. Report verified completed count separately. Applies to ranked B4/B5 and ranked C. |
| Standings coverage | Observed distinct standing records / reported participants where count semantics align, with mismatches shown separately. Applies to standings and deck denominators. |
| Placement validity | Valid unambiguous rank records / standings assessed, plus duplicate ranks and holes by event. Applies to ranked cohorts. |
| Archetype classification coverage | Known mapped archetypes / eligible standings, including by rank subset. Applies to B4/B5 and archetype-related C. |
| Decklist coverage | C8-001, by format, rank and mode. Applies to composition, adoption and cost. |
| Complete decklist rate | Quantity-complete lists / available lists, by format rule. Also report assessable/available. Standard 60-card quantity alone establishes quantity completeness. |
| Set-code coverage | Applicable entries with nonempty valid set code / applicable card entries. Applies to C1/C2, identity and cost. |
| Collector-number coverage | Applicable entries with usable collector number strings / applicable entries. Applies to printing identity. |
| Card identity mapping rate | Entries mapped unambiguously / eligible entries at stated canonical grain. Also report quantity-weighted and ambiguous counts. |
| Price coverage | C8-002 and fully priced eligible decks / all otherwise eligible decks. Applies to price joins and affordability. |
| Historical time-window coverage | Observed valid comparable slices / expected slices in declared windows, with gaps and censoring flags. No known expected universe yields unknown coverage. |
| Source freshness | Evaluation time minus latest successful observation time for each source and expected cadence. Track collection lag separately. |
| Duplicate-record rate | Redundant rows within the intended key and snapshot / input rows. Separate intentional historical snapshots. |
| Referential integrity | Facts with resolvable required foreign keys / applicable facts, by relationship. Separate unresolved from optional links. |

Dataset B preserves all standings, including null placements and unknown archetypes, regardless of deck availability. Distinguish scheduled, ongoing, completed, cancelled and unknown events when supported. Official final-result views require verified completion. Provide configurable size strata, and preserve formats and modes separately. Windowed player metrics require permitted stable identities and fully observed follow-up. First observed means first within the accessible history. An observation gap can reflect incomplete coverage.

Dataset C preserves all available lists and entries, with missing and incomplete separated. Support Top 8, Top 16, Top 32 and all available as views. Require suitable completeness for composition, verified set attribution for set metrics, and applicable quote coverage for cost. Preserve source identifiers pending canonical resolution. Unknown commercial quantities and prices stay unknown.

## Interpretation risks

Recent entries and provider accessibility shape the observed population. Online versus in-person coverage and Top N selection can distort card observations. The sampled in-person decklist gap demonstrates a missingness pattern with an unverified mechanism. Validate comparisons across shared format, size, mode, rank and window, and report selection losses.

Unknown completion, unstable identities, reprints and alternate-art ambiguity affect attribution. Online decklists give no evidence of physical purchases. Sparse price history and incomplete release cycles limit inference and forecasting. Use point-in-time joins for price, legality and entity mappings, with holdouts ordered by time. Release models should address rotation, concurrent launches, calendar and population shifts, and disclose unmeasured confounding. [Baseline evidence](../data_sources/limitless_tcg.md)
