# Conceptual data model

This is a proposed logical model. Dataset A preserves immutable source-specific responses, request metadata, run timestamps, content hashes and provenance for replay. Dataset B models competition and keeps full standings, even where individual decklists are absent. Dataset C models deck composition, card identities and market observations. Datasets B and C share a MongoDB operational database. The facts and dimensions below describe analytical grains for future Parquet exports and optional DuckDB marts. [Database design](database_design.md)

## Grain, candidate keys and relationships

Keys below are design candidates. Provider-issued identifiers observed in H1 require scope and stability verification. Join through surrogate keys with versioned provider-to-canonical crosswalks. Unresolved or ambiguous crosswalks retain original keys, evidence and status.

| Proposed entity | Grain and candidate key | Relationships |
| --- | --- | --- |
| dim_date | One UTC calendar date, date key | Role-playing schedule, result, release, legality and market observation dates |
| dim_game | One canonical game, surrogate plus scoped source code | Parent of formats, tournaments and cards |
| dim_format | One game format version, game + canonical format + validity interval | Game and many tournaments |
| dim_organizer | One version of a provider-scoped organizer, provider + ID + valid from | Many tournaments, labels versioned |
| dim_player | One permissioned identity version, provider + source key crosswalk to optional canonical key | Many standings, access restricted |
| dim_archetype | One rule-era archetype, provider + game + format context + source archetype ID + validity | Many standings, versioned labels |
| dim_set | One game set, game + canonical set key | Many printings; temporal release records by region/platform |
| dim_gameplay_card | One verified rules-equivalent card, game + canonical identity | One-to-many printings |
| dim_card_printing | One verified printing and variant/language grain, canonical printing key | Gameplay card, set and optional market product mappings |
| dim_market_product | One marketplace product at printing, language, condition and variant grain, marketplace + scoped product key | Canonical printing and many price observations |
| fact_tournament | One observed tournament version, provider + game + source tournament ID + snapshot key | Game, format, organizer, scheduled date and A provenance |
| fact_standing | One source standing in a tournament snapshot, tournament snapshot key + source row locator | Tournament, optional player and archetype. Placement is an attribute |
| fact_match (future) | One verified match in a tournament snapshot, tournament snapshot key + verified provider match identity | Tournament and up to two standing references, allowing verified byes |
| fact_deck | One deck slot version per standing snapshot, standing key + deck slot | Standing owns tournament lineage |
| fact_deck_card | One entry per deck/category/source ordinal, deck key + category + ordinal | Deck and optional source-to-canonical printing mapping |
| fact_card_price | One observed quote, provider + market product + observed time + price type + source revision | Market product, date, run evidence and currency |

Release and legality relations are temporal. Release grain is set, region, channel/platform and release type. Legality grain is game, format, identity, region and validity interval. Preserve evidence and known-at time so historical joins cannot use later corrections in earlier model runs. Maintain a distinct snapshot ID even when records repeat in multiple runs. Analytical views deduplicate retries and repeated observations and take one approved snapshot per logical tournament and deck slot as of the cutoff. Cross-provider merging requires verified event equivalence and preserved source lineage. Unknown equality remains unresolved.

```mermaid
erDiagram
    DIM_GAME ||--o{ DIM_FORMAT : defines
    DIM_GAME ||--o{ FACT_TOURNAMENT : scopes
    DIM_FORMAT |o--o{ FACT_TOURNAMENT : classifies
    DIM_ORGANIZER |o--o{ FACT_TOURNAMENT : organizes
    DIM_DATE |o--o{ FACT_TOURNAMENT : schedules
    FACT_TOURNAMENT ||--o{ FACT_STANDING : records
    FACT_TOURNAMENT ||--o{ FACT_MATCH : contains
    DIM_PLAYER |o--o{ FACT_STANDING : identifies
    DIM_ARCHETYPE |o--o{ FACT_STANDING : classifies
    FACT_STANDING ||--o{ FACT_DECK : submits
    FACT_DECK ||--o{ FACT_DECK_CARD : contains
    DIM_SET ||--o{ DIM_CARD_PRINTING : publishes
    DIM_GAMEPLAY_CARD ||--o{ DIM_CARD_PRINTING : represents
    DIM_CARD_PRINTING |o--o{ FACT_DECK_CARD : maps
    DIM_CARD_PRINTING |o--o{ DIM_MARKET_PRODUCT : maps
    DIM_MARKET_PRODUCT ||--o{ FACT_CARD_PRICE : prices
    DIM_DATE ||--o{ FACT_CARD_PRICE : observes
```

## Analytical dimensions

Cardinalities are qualitative design expectations. “Version” means retain effective dates or mappings as needed for historical replay. Optional attributes remain null or explicit unknown.

| Dimension | Business purpose | Candidate source and observed or proposed input | Cardinality / nullable | Identity and history | Readiness |
| --- | --- | --- | --- | --- | --- |
| Game | Partition rules and sources | Play `game` and catalog `id` | Low / no | Version provider mapping | AVAILABLE |
| Date and time | Period and as-of views | Play `date`, manifest timestamp, proposed actual end | High / conditional | UTC role semantics, preserve original offset | PARTIAL |
| Tournament | Drill into competition | Play details `id` scoped to provider/game | High / no | Snapshot versions and cross-provider evidence | AVAILABLE |
| Tournament format | Compare compatible rules | Play `format`, catalog `formats` | Low per game / yes | Version format/rule mapping | AVAILABLE |
| Event mode | Segment channel coverage | Play `isOnline` and `platform` | Low / yes | Preserve unknown and revisions | AVAILABLE |
| Organizer | Observe contribution | Play `organizer.id`, `organizer.name` | Medium / yes | Scoped ID and name history | AVAILABLE |
| Player identity | Engagement across events | Play standings `player` | High / yes | Permission and stability checks, versioned crosswalk | UNVERIFIED |
| Deck archetype | Metagame and ranked conversion | Play standings `deck.id`, `deck.name` | Medium / yes | Scope to game/provider and taxonomy version | PARTIAL |
| Placement range | Select rank cohorts | Play `placing`, derived rank band | Low / yes | Version threshold and tie policy | PARTIAL |
| Tournament size range | Control opportunity and size effects | Play `players`, derived size bins | Low / yes | Version bin policy | AVAILABLE |
| Card category | Composition by role | Observed decklist array name | Low per game / yes | Game-scoped taxonomy | AVAILABLE |
| Gameplay card | Aggregate equivalent printings | Proposed catalog identity | High / yes | Evidence-backed equivalence versions | EXTERNAL_REQUIRED |
| Card printing | Identify exact representation | Play item `set` + `number`, proposed catalog variant | High / yes | Preserve scoped key and mapping versions | PARTIAL |
| Card set | Compare product adoption | Play item `set`, proposed catalog | Medium / yes | Game-scoped set code and catalog history | PARTIAL |
| Rarity | Compare variant use | Proposed catalog rarity | Low per game / yes | Printing-level mapping | EXTERNAL_REQUIRED |
| Card mechanic | Track mechanics and interactions | Proposed catalog tags | Medium, many-to-many / yes | Version taxonomy and bridge | EXTERNAL_REQUIRED |
| Marketplace | Segment observations | Proposed pricing provider marketplace | Low / no for comparable quote | Stable market namespace | EXTERNAL_REQUIRED |
| Currency | Price comparability | Proposed quote currency and dated FX | Low / no for priced view | Preserve original currency and FX vintage | EXTERNAL_REQUIRED |
| Card language | Price and printing match | Proposed catalog and market product language | Low / yes | Match exact variant, preserve unknown | EXTERNAL_REQUIRED |
| Card condition | Price comparability | Proposed market product condition | Low / yes | Version marketplace grading mapping | EXTERNAL_REQUIRED |
| Product release cycle | Align time from launch | Proposed regional release and platform schedule | Medium / yes | Use dated scope-specific anchor and revisions | EXTERNAL_REQUIRED |
| Competitive legality period | Match eligibility as of event | Proposed legality validity dates | Medium / yes | Version rules and known-at timestamps | EXTERNAL_REQUIRED |

[Field-level requirements](../business/metric_data_requirements.md) · [Acquisition contracts](acquisition_extension_strategy.md)

The [H1-backed operational proposal](mongodb_collection_schema_proposal.md) identifies five initial MongoDB collection candidates. These are proposals for future storage. The analytical grains and optional canonical entities described here remain available for later phases.

