# Business use cases

## UC-01 Competitive Ecosystem Health

Organized play, community, balance and organizers use this view to plan attendance capacity, channels, calendar and format support and to identify balance questions. Assess whether observed participation is growing, which formats and organizers account for it, whether players return, and which archetypes concentrate or over-index in ranked results.

- Primary KPIs: observed unique active competitive players (B1-009), total participation (B1-002), and HHI (B4-007).
- Drivers: format share (B3-002), organizer event counts (B3-006), repeat participation (B2-006), and archetype lift (B5-004).
- Inputs: B, all standings, completion evidence for ranked cohorts and permitted stable player keys for longitudinal analysis. Independent coverage evidence is needed when using regions or comparing coverage over time.
- Guardrails: comparable windows, classification and placement coverage, stable identity, event-size strata and censoring. API observations represent the accessible tournament population.
- Proposed views: volume and participation trend, format/channel breakdown, Top 16 vs field shares, cohort retention.
- Future AI question: “How has observed participation changed in the last four weeks, and which archetypes are overrepresented in verified Top 16 results?”

## UC-02 New Set Performance

Product managers, organized play and design teams use this to assess adoption breadth, the pace and persistence of adoption, concentration among a few cards, changes in participation, and whether builds emerge or evolve after releases. Decisions include which launches warrant follow-up and which format or product hypotheses merit investigation.

- Primary KPIs: set penetration (C2-002), competitive set utilization (C2-005), and adoption velocity (C2-006).
- Drivers: within-set concentration (C2-004), participation growth around release (B6-001), emerging builds (C5-012), turnover (B6-005) and competitive set lifecycle (C2-007).
- Inputs: B and C plus authorized catalog, regional product dates, card legality, platform availability, and printing-to-gameplay mappings.
- Guardrails: coverage by event mode and rank, comparable regions/formats and adequate pre/post history. Observed trends are descriptive and may reflect rotation, releases, scheduling or coverage changes.
- Proposed views: release-relative penetration curves, utilization by eligible pool, top contributing printings and matching event cohorts.
- Future AI question: “Which newly released sets have the highest observed penetration, and is their adoption driven by a few cards?”

## UC-03 Market Demand & Competitive Affordability

Market intelligence, retailers, analysts and players use this to identify widely used and expensive cards, compare archetype affordability, and investigate whether usage and prices co-move. Future forecasts may identify signals for review once historical validation is possible.

- Primary KPIs: card inclusion-rate growth (C1-009), median competitive deck acquisition cost (C4-004), and card price growth (C3-002/C3-003).
- Drivers: archetype cost (C4-007), budget share (C4-009), usage-price correlation (C3-009), and price coverage (C8-002).
- Inputs: C with B standing context, verified card identity and legality, authorized historical price observations, and dated FX where relevant.
- Guardrails: compatible price types and segments, quote age, deck and price coverage, temporal leakage and cohort selection. Estimated acquisition cost describes a pricing scenario.
- Proposed views: adoption and price timelines, distribution of priced deck totals, price-coverage breakdown and budget filter.
- Future AI question: “Which successful archetypes have the lowest estimated cost, and what coverage limits the conclusion?”

## Future AI Analyst contract

Resolve each question to canonical IDs and definition versions from the [catalog](kpi_catalog.md). Deterministic SQL or analytical tools should compute results and return evidence, as-of time, denominator, cohort and coverage. RAG should retrieve definitions, methodology and source limitations. The analyst should disclose undefined or unavailable metrics and cite the evidence supporting every quantitative answer. Example follow-ups include whether the meta is becoming more concentrated, which cards show increasing adoption and prices, and what data-quality limitations affect a conclusion.
