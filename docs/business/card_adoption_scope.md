# Active product scope

TCG Intelligence — Card Adoption & Product Intelligence Platform is an independent portfolio project for distributors, wholesalers and retailers. It will show observed competitive card and expansion-set adoption in a small reproducible dashboard and explain results through a planned AI analyst with deterministic tools and RAG. The portfolio will demonstrate data engineering, applied ML, LLM and agent skills. Any ML experiment needs adequate historical data and a measurable evaluation goal.

Use tournament and standing observations for cohort filters, statistical context, stable observation references and provenance. Defer player identity, retention and engagement, organizer management, matchups and win rates, geography, tournament performance management, complex identity resolution, sealed SKU management and sales forecasting. Exclude player names, identifiers and countries from the analytical layer. Usage measures describe observed competitive deck composition. They cannot establish actual sales, inventory demand, sealed purchases, ownership or consumer market share.

## Cohorts and identity

Start with online Pokémon TCG Standard. Select one coherent observation per tournament. Database analytics require a published group. Use archive-verified equivalents for permitted offline analysis. Observed deck composition does not require final ranks. Completion remains unknown when independent evidence is absent. Count only available, structurally valid, quantity-complete decks meeting the applicable expected-size rule. Size is a composition check and does not establish legality. Disclose events, standings, eligible decks, covered quantities, missing and excluded rows, and decklist availability by mode and format (all-standing **C8-001**). Leave undefined denominators and unknown coverage null.

Within the Limitless source scope, identify a recorded printing by game, set code and string collector number. Preserve provider in provenance and the existing storage namespace. Treat different numbers as distinct and use names only for display. An expansion groups printings. A sealed product is a retail SKU that can contain cards or packs from one or more expansions and has no active analytical grain.

## Active metrics

The [148 canonical definitions](kpi_catalog.md) and [previous 15-MVP selection](mvp_metric_selection.md) remain historical baselines. ADOPT-01 and ADOPT-02 are proposed product IDs outside that registry. They do not change canonical definitions.

| ID and question | Numerator / denominator | Grain, required fields and eligibility | Readiness and limitation |
| --- | --- | --- | --- |
| C1-001 Card Inclusion Rate. How widely is this printing used? | Distinct including decks / all eligible decks | Printing × cohort; group ID, deck ID, printing tuple, positive quantity. Use decks with assessable printing attribution. | H1 exploratory, subject to deck coverage. |
| C1-002 Total Copies Used. How much deck space does it occupy? | Sum valid quantities / no denominator | Printing × cohort; same inputs as C1-001. | H1 exploratory. Copies are observed deck slots. |
| C1-003 Mean Copies per Including Deck. How many copies are used when included? | C1-002 / distinct eligible including decks | Printing × cohort; same inputs as C1-001. | H1 exploratory. Null if no including decks. |
| C1-009 Inclusion Rate Growth. Is use rising? | Current minus prior inclusion / prior inclusion; show percentage-point change as context | Printing × two comparable periods; C1-001 plus scheduled date and coverage by period. | History required. Null for zero baseline or incomparable windows. |
| C2-002 Set Penetration Rate. How many decks include the set? | Distinct decks containing the set / eligible decks with assessable set attribution | Source set × cohort; group ID, deck ID, set code and positive quantity. | H1 exploratory, disclose attribution coverage. |
| C2-001 Set Usage Share. What share of copies is attributed to the set? | Valid copies attributed to the set / all eligible copies with known set attribution | Source set × cohort; deck ID, set code and quantity. | H1 exploratory, quantity-weighted. |
| C2-005 Set Card Utilization Rate. How much of the eligible set appears? | Distinct eligible catalog printings observed / distinct eligible catalog printings in the set | Catalog set × cohort and declared legality date; printing tuple, full validated inventory and legality evidence. | Catalog and date-specific eligibility required. A provider card count or observed printings alone cannot supply the denominator. |
| ADOPT-01 Set Penetration Growth. How has set reach changed? | Current C2-002 minus prior C2-002; no ratio denominator, report percentage points | Set × two matched periods; C2-002 plus dates and coverage. | History required. Adjacent comparable calendar periods differ from C2-006's release-relative elapsed-time rate. |
| C2-006 Set Adoption Velocity. How fast does penetration rise after release? | Difference in comparable release-relative C2-002 / elapsed weeks | Set × matched release-age windows; C2-002, event date and verified release anchor with date type and region or platform. | History and release data required. Report percentage points per week and disclose censored windows. |
| ADOPT-02 Top-5 Card Concentration. Do a few printings account for the set's copies? | Sum valid copies of five most-used distinct printings / all eligible copies in the set with assessable printing identity | Source set × cohort; printing tuple, deck ID and quantity. Use all printings if fewer than five. Break quantity ties by exact printing key for reproducible membership. | H1 exploratory. This is a top-five share. C2-004 uses squared shares across all printings. |

All observed deck and cohort inputs come from [Limitless Play evidence](../data_sources/card_adoption_sources.md). Enrollment totals and standings count are context, and neither replaces the eligible-deck denominators. H1 single-cohort results are bounded by source selection and online coverage. Live real-data computation remains retention-blocked.

Phase 0.2.5 implements the six single-cohort calculations and time slices on the existing published-observation model. Synthetic validation exercises the production query interface while real storage remains gated. [Analytics bootstrap](../architecture/card_adoption_bootstrap.md)

The active real cohort is Portfolio Dataset v1. Report adoption among sampled Top-64 standings using qualifying decks, with reported participants, original standings, qualifying standings and list quality disclosed independently. Preserve the six implemented formulas and unknown completion. [Selection and coverage rules](../architecture/portfolio_dataset_v1.md)

## Optional price scope

| ID and question | Definition and grain | Inputs and gates |
| --- | --- | --- |
| C3-001 Card Market Price. What is the reference price? | Latest comparable observation at or before as-of time per matched market product; no denominator. | Printing match, source, timestamp, currency, price type and applicable variant or condition. Require allowed storage, exact unambiguous mapping and a staleness rule. |
| C3-002 / C3-003 Card Price Change. How did price move in 7 or 30 days? | Current minus prior comparable price / prior price, per printing, market segment and horizon. | C3-001 plus historical observations at both anchors. Zero or missing baseline is undefined. Rolling average fields do not substitute for time points. |
| C3-009 Usage–Price Relationship. Do changes move together? | Spearman correlation of aligned inclusion and price changes by printing and comparable windows; no business ratio denominator. | C1-001, C3-001, matched time series and sufficient paired observations. Disclose support and exclusions. Association does not establish causality. |

Prefer permitted Cardmarket-derived EUR observations. Missing or ambiguous prices stay unknown. Keep price integration outside the first dashboard dependency chain.
