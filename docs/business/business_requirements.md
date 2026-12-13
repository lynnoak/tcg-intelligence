# Business requirements

The [active card adoption requirements](card_adoption_scope.md) supersede the broader product positioning below. The historical requirements remain available for provenance and KPI reconciliation. The active analytical layer excludes player identifiers, names and countries.

**TCG Intelligence — Competitive Ecosystem, Product Adoption & Market Intelligence Platform** is an independent portfolio project, unaffiliated with Pokémon, Limitless TCG or any publisher. Pokémon TCG is the initial game.

Hypothetical publisher users include organized play, product management, game design and balance, market intelligence, and community and engagement teams. Secondary stakeholders include tournament organizers, retailers, competitive players and market analysts. The platform aims to help them plan events, assess competitive adoption and examine affordability.

The evidence universe is observed competitive participation and permitted secondary-market observations. Official sealed sales, publisher revenue, production volumes, distributor inventory, actual player purchasing behavior, complete worldwide results and complete historical records are outside current access. Competitive set adoption and inclusion are demand proxies. Secondary-market prices are price signals and deck costs are acquisition estimates. Sales inference would require authorized commercial evidence.

## Verified baseline

Phase 0.2.1 reported 10 most recent returned Pokémon TCG entries under the sampled API query, with event completion unverified. Seven were online, three in person, and the reported participant count totaled 479. The sample had 128 expected and observed Top 16 standings and 97 available lists (75.78%). All 31 missing lists came from sampled in-person events. All available lists summed to 60 cards. The 2,407 sampled card rows had 324 distinct names and 342 distinct source set/collector-number pairs. Set codes and collector numbers were present throughout sampled card rows. Dedicated card IDs, prices and event geography were absent. Across full standings, 24 placements were explicitly null. These findings apply to the observed sample.

The successful run made 22 anonymous requests and observed a 50-request-per-300-second advertised limit. Original hashes and offline replay were verified. Seventeen tests passed in Phase 0.2.1. The source decision remains Conditional GO. [Investigation](../data_sources/limitless_tcg.md) · [Observed schema](../data_sources/limitless_api_schema.md)

## Delivery scope

Trace business questions through canonical metric IDs, inputs, source evidence, warehouse grain, priorities and eventual decision tools. This phase delivers specifications. Production acquisition, database objects, KPI computation, dashboards and AI capabilities are future work. Source permissions, local data sensitivity, historical coverage and metric eligibility govern that work. [Use cases](business_use_cases.md) · [Architecture](../architecture.md)

Phase 0.2.2b.4 assesses the data available for each canonical definition and selects a 15-metric P0 MVP. The registry preserves the canonical requirements and records current access and evidence gaps independently. [Gap analysis](kpi_gap_analysis.md) · [MVP](mvp_metric_selection.md)
