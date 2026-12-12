# Card & Market Intelligence

Use one eligible deck snapshot per standing and deck slot. The default grain is deck, card entry, source printing, or market product at an as-of timestamp, aggregated within compatible game, format, mode and UTC windows. Show Top 8, Top 16, Top 32 or all available as a named cohort. Quantities are copies, counts are decks/cards/products as stated, and ratios are proportions. Recompute numerator and denominator from atomic records for rollups. Pin identity grain and catalog version. Source printing means provider + game + set code + collector number, with no assumption that this is globally unique. Gameplay identity requires verified equivalence. Name is a display label. Shares involving missing identity require a disclosed eligibility policy.

The question describes intended decision context. Each calculation defines the numerator and denominator where applicable. Counts, sums and quantiles have no ratio denominator unless stated. An empty or invalid denominator is undefined. Publish denominators and applicable exclusions by cohort. Set minimum sample sizes, lookback, thresholds and confidence policy during validation by decision and cohort. These are configurable design parameters. See the [catalog](kpi_catalog.md), [field matrix](metric_data_requirements.md) and [quality rules](data_quality_guardrails.md).

## C1 Card adoption

UC-02 and UC-03. Use inclusion and quantity to identify competitive demand proxies. Compare same-format, same-rank and same-channel cohorts. These volumes measure deck construction.

### C1-001

**Card Inclusion Rate** — How widely is a card played? Distinct eligible available composition-qualified decks containing identity / all eligible available composition-qualified decks. Default to source printing key until gameplay identity is verified.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k).

### C1-002

**Total Copies Used** — How much observed deck space does a card occupy? Sum valid quantities for identity across eligible decks. Unit is copies.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k).

### C1-003

**Average Copies per Including Deck** — How many copies are used when included? C1-002 / distinct eligible decks containing identity.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k).

### C1-004

**Average Copies per Eligible Deck** — How much deck space does a card occupy overall? C1-002 / all eligible decks. A confirmed absence contributes zero.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k).

### C1-005

**Top 8 Card Inclusion Rate** — How widely is a card played in Top 8? C1-001 restricted to decks at valid places 1–8.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [J](metric_data_requirements.md#j).

### C1-006

**Top 16 Card Inclusion Rate** — How widely is a card played in Top 16? C1-001 restricted to decks at valid places 1–16.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [J](metric_data_requirements.md#j).

### C1-007

**Cross-Archetype Card Usage** — Which archetypes use a card? C1-001 by known archetype, with number of adequately observed archetypes using the card.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s).

### C1-008

**Card Category Distribution** — How do Pokémon, Trainer, and Energy divide deck space? Sum valid quantities in category / all eligible card quantities with known category.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d).

### C1-009

**Card Inclusion-Rate Growth** — Which cards are gaining competitive adoption? Relative change in C1-001 across comparable periods. Report absolute percentage-point change as context.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h).

### C1-010

**Card Usage Lifecycle** — How does usage change over time? Time series of C1-001 with volume, first observed, peak and last observed windows.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h).

## C2 Set adoption

UC-02. Use adoption views for launch review. Report printing-set attribution separately from original gameplay-card introduction. Track reprints and alternate art/rarity without counting each variant as a new gameplay card. Set use is a competitive proxy.

### C2-001

**Set Usage Share** — What fraction of competitive card copies comes from a set? Copies attributed to source set / all eligible copies with known set attribution.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k).

### C2-002

**Set Penetration Rate** — How broadly does a set appear across decks? Eligible decks with at least one card attributable to set / all eligible decks. Require sufficient set mapping to assess presence or absence.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k).

### C2-003

**Top Deck Set Share** — How much ranked deck space comes from each set? C2-001 within configured Top N and report the rank cutoff.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [J](metric_data_requirements.md#j).

### C2-004

**Competitive Usage Concentration within a Set** — Is set use concentrated in a few printings? Sum squared within-set quantity shares by source printing.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k).

### C2-005

**Competitive Set Utilization Rate** — How broad is usage across the eligible catalog? Distinct eligible catalog identities from set seen in eligible decks / distinct eligible identities in that set catalog, at identical identity grain and legality date.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c).

### C2-006

**Set Adoption Velocity** — How quickly does set penetration rise? Difference in C2-002 between comparable release-relative periods / elapsed weeks, in percentage points per week.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### C2-007

**Competitive Set Lifecycle** — How long does set use persist? Track C2-002 and C2-005 by elapsed time from verified release anchor and disclose truncated follow-up.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### C2-008

**Set Substitution** — Do newer sets coincide with changes in older set usage? Report paired percentage-point changes in comparable C2-001 windows by set and mapped gameplay identity. Interpret as observed shifts.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### C2-009

**Time to Adoption Threshold** — When does penetration reach the configured level? Days from chosen release anchor to first eligible time bin with C2-002 at or above threshold. Right-censor unresolved crossings.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### C2-010

**New Set Adoption Forecast** — What adoption is plausible for an upcoming set? Forecast future C2-002 with intervals using features available at forecast time and hold out entire release cycles.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### C2-011

**Cross-Set Adoption Comparison** — Which sets are adopted faster? Compare C2-002 at matched release age and common format/channel mix, with uncertainty by event and cycle.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### C2-012

**Set Adoption Curve Modeling** — What path does penetration follow? Fit bounded release-age response to eligible deck-level set presence and report curve and intervals.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

## C3 Secondary-market intelligence

UC-03. Use comparable market time series for price monitoring. Separate listing, reference and completed transaction prices. Segment currency, marketplace, language, condition and variant. FX transformations require dated rates and a documented convention. Keep quoted price distributions separate from sealed-product expected value. Commercial measures require authorized data.

### C3-001

**Card Market Price** — What is the reference price in a defined market segment? Use documented price type and provider policy to select the latest eligible observation at or before as-of time per market product.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C3-002

**7-Day Price Growth** — How has the card price moved in a week? Relative change between C3-001 at as-of date and seven days earlier under a common segment and staleness policy.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [H](metric_data_requirements.md#h).

### C3-003

**30-Day Price Growth** — How has the card price moved in a month? Relative change between C3-001 at as-of date and 30 days earlier.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [H](metric_data_requirements.md#h).

### C3-004

**Price Volatility** — How variable are price moves? Sample standard deviation of consecutive log price returns on a regular observation grid. Unit is per-grid-period return.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [H](metric_data_requirements.md#h).

### C3-005

**Set Price Distribution** — How are priced printings valued within a set? Report configured quantiles of comparable C3-001 across eligible printing products, using one product variant per selected stratum.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C3-006

**High-Value Card Share** — How common are high-priced set printings? Comparable priced printings above configured price threshold / comparable priced printings.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C3-007

**Set Value Concentration** — How concentrated are reference prices within a set? Sum squared price shares across comparable priced printings, using one reference observation per printing in the stratum.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C3-008

**Cross-Market Price Spread** — How different are prices across markets? Comparable C3-001 in market A minus market B for a matched printing and timestamp. Use common currency only with dated FX policy.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C3-009

**Usage-Price Correlation** — Do adoption and prices move together? Spearman correlation between aligned C1-001 and C3-001 changes within comparable temporal and identity grains.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [H](metric_data_requirements.md#h).

### C3-010

**Price Response Lag** — At what lag are movements most associated? Lag of highest absolute cross-correlation between preprocessed adoption and price changes over registered candidate lags.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [H](metric_data_requirements.md#h).

### C3-011

**Reprint Price Impact** — How do original printing prices move around a reprint? Estimate deviations from pre-reprint trajectory against comparable non-reprinted printings with uncertainty.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### C3-012

**Card Price Forecast** — What future price range is plausible? Predict C3-001 at a configured horizon, with rolling-origin error and prediction intervals.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [H](metric_data_requirements.md#h).

### C3-013

**Price Anomaly Detection** — Which moves merit review? Flag out-of-sample price residuals outside configured robust prediction bands.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [H](metric_data_requirements.md#h).

### C3-014

**Actual Transaction Volume** — How many copies traded? Sum verified completed units over product, market and window after removing reversals and duplicate transactions.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [Y](metric_data_requirements.md#y).

### C3-015

**Market Liquidity** — How quickly do comparable offers sell? Median elapsed listing-to-completed-sale time with explicit censoring for unsold offers.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [Y](metric_data_requirements.md#y), [H](metric_data_requirements.md#h).

### C3-016

**Inventory Turnover** — How fast does stock cycle? Verified units sold / average on-hand units on the same product and window basis.

Inputs [C](metric_data_requirements.md#c), [Y](metric_data_requirements.md#y), [H](metric_data_requirements.md#h).

### C3-017

**Supply-Demand Imbalance** — Does observed demand exceed offered supply? Verified units requested minus comparable units offered over a shared market interval. Sales alone measure fulfilled demand.

Inputs [C](metric_data_requirements.md#c), [Y](metric_data_requirements.md#y), [H](metric_data_requirements.md#h).

### C3-018

**Sealed-Product Sales** — How many sealed units sold? Sum verified completed sealed-product sales, net of returns, within authorized commercial scope.

Inputs [C](metric_data_requirements.md#c), [Y](metric_data_requirements.md#y), [H](metric_data_requirements.md#h).

## C4 Deck affordability

UC-03. Use monetary estimates for affordability review. Declare pricing basis, as-of time, currency, shipping/tax policy, quantity availability and max quote age. Listed printing and minimum playable estimates describe potential acquisition cost. The minimum playable method is a per-card lower-cost estimate and may assume independent purchases. Missing prices remain unknown, and entry and quantity coverage accompany estimates.

### C4-001

**Listed Printing Deck Cost** — What would the listed printings cost? Sum quantity × applicable point-in-time price for each recorded printing after canonical mapping. Require quotes for every entry to publish a total.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C4-002

**Minimum Playable Deck Cost** — What is the lowest estimated cost using equivalent legal printings? Sum quantity × lowest comparable eligible price across verified legal gameplay-equivalent printings for each required card. Require complete priceable deck.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [L](metric_data_requirements.md#l).

### C4-003

**Average Competitive Deck Cost** — What is the average eligible deck cost? Sum complete C4-001 or C4-002 estimates / eligible fully priced decks. Declare cost basis.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C4-004

**Median Competitive Deck Cost** — What is the typical acquisition estimate? Median complete deck totals on a declared C4-001 or C4-002 basis.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C4-005

**Minimum Observed Competitive Deck Cost** — What was the cheapest eligible observed deck? Minimum complete comparable deck total on declared cost basis.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C4-006

**Deck Cost Distribution** — How broad is the cost range? Configured quantiles or bins of comparable fully priced deck totals.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C4-007

**Cost by Archetype** — Which archetypes are more affordable? C4-004 and sample size by known archetype and declared cost basis.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [S](metric_data_requirements.md#s).

### C4-008

**Average Top 16 Deck Cost** — How expensive are ranked decks? C4-003 restricted to valid places 1–16 in verified completed events.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [J](metric_data_requirements.md#j).

### C4-009

**Budget Competitive Deck Share** — What fraction is within budget? Fully priced eligible decks at or below stated budget / all fully priced eligible decks, with pricing eligibility rate disclosed.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C4-010

**Deck Cost Concentration** — Which cards dominate a deck’s estimate? Sum squared card-entry cost shares after consolidating duplicate pricing keys in the deck, defined for positive totals.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C4-011

**Cost-Performance Relationship** — Is cost associated with finishing position? Estimate association between comparable deck cost and Top N outcome controlling for event and archetype. Require full-field coverage.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [J](metric_data_requirements.md#j), [S](metric_data_requirements.md#s).

### C4-012

**Deck Upgrade Cost** — What would a list change cost? Sum positive target-minus-base gameplay quantities × applicable legal replacement prices at shared as-of time. Exclude resale proceeds unless verified.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [L](metric_data_requirements.md#l).

### C4-013

**Affordability Change Following Set Release** — Did estimated costs move near release? Compare C4-004 in matched pre/post cohorts and aligned price observation policy, reporting uncertainty.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### C4-014

**Affordable Competitive Deck Recommendation** — Which observed successful decks meet a budget? Rank eligible legal observed decks with verified ranked results and complete C4-002 estimates within budget. Show cost and performance evidence.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v), [J](metric_data_requirements.md#j), [S](metric_data_requirements.md#s), [L](metric_data_requirements.md#l).

## C5 Deck construction and associations

UC-02 and UC-03. Use co-occurrence and clustering to investigate deck construction. Compare global and within-archetype cohorts, publish support counts, and validate on independent events. Candidate methods include Apriori, FP-Growth, Jaccard, quantity-weighted similarity, hierarchical clustering and community detection. Co-occurrence does not establish gameplay synergy.

### C5-001

**Card Co-occurrence** — Which cards appear together? Count eligible decks containing both identities after deduplicating within deck.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s).

### C5-002

**Association Support** — How common is a pair? C5-001 / all eligible decks in the slice.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s).

### C5-003

**Association Confidence** — How often does B appear when A does? C5-001 / eligible decks containing A. Report direction.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s).

### C5-004

**Association Lift** — Does B accompany A more than expected under independence? C5-003 / C1-001 for B in the identical cohort.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s).

### C5-005

**Core Card Identification** — Which cards recur within an archetype? Select and rank C1-001 within archetype against configured support and inclusion parameters.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s).

### C5-006

**Deck Similarity** — How similar are two lists? Jaccard intersection / union of identities, or sum minimum quantities / sum maximum quantities under stated weighted option.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k).

### C5-007

**Intra-Archetype Diversity** — How varied are builds within an archetype? Mean of 1 minus C5-006 across distinct within-archetype deck pairs with event-aware uncertainty.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s).

### C5-008

**Card Substitution Analysis** — Which cards trade places across comparable builds? Compare conditional inclusion of alternatives within matched archetype and time slices, controlling for list structure where possible.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s), [H](metric_data_requirements.md#h).

### C5-009

**Deck Clustering** — What recurring builds appear? Cluster on distance 1 minus C5-006 and report cluster sizes, representative lists and stability.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s).

### C5-010

**Deck Evolution** — How do builds change over time? Track cluster share and representative-card changes across comparable windows.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s), [H](metric_data_requirements.md#h).

### C5-011

**Card Association Network** — Which card groups are connected by repeated co-use? Build graph edges from C5-004 subject to configured support and stability rules. Report communities and edge evidence.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s).

### C5-012

**Emerging Deck Builds** — Which build clusters are gaining share? Track growth in stable cluster shares across matched windows and flag configured persistence.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s), [H](metric_data_requirements.md#h).

## C6 Card lifecycle

UC-02 and UC-03. Use cohort trajectories for lifecycle review. Show first/last observation and coverage gaps. Both edges can censor lifespan, and model inputs must be available before prediction.

### C6-001

**First Observed Competitive Usage** — When does a card enter the observable record? Earliest eligible event observation with positive identity quantity. Mark left-censoring.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h).

### C6-002

**Peak Inclusion Rate** — When was inclusion highest in the observed window? Maximum comparable period C1-001 with its date and denominator.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h).

### C6-003

**Time to Peak Adoption** — How quickly did observed usage peak? Elapsed days between C6-001 and qualifying C6-002 period start.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h).

### C6-004

**Competitive Lifespan** — How long does observed usage persist? Days between first and last eligible positive observations, with censoring flags and coverage gaps.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h).

### C6-005

**Adoption Decay Rate** — How quickly does usage fade after an observed peak? Post-peak slope of C1-001 across comparable windows. Unit is percentage points per period.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h).

### C6-006

**Card Replacement Velocity** — How rapidly does a comparable replacement take deck share? Difference in relative inclusion between verified alternatives per elapsed week after a chosen anchor.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### C6-007

**Rotation Impact** — How does inclusion change near legality transitions? Compare C1-001 by rotation eligibility and event-time period, showing pre-trends and comparison cohorts.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### C6-008

**Reprint Impact** — How do gameplay and printing usage move near a reprint? Compare gameplay-level and printing-level C1-001 in matched pre/post windows.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### C6-009

**Future Card Adoption Forecast** — What inclusion range is plausible? Forecast C1-001 at a stated horizon with rolling-origin validation, intervals and a persistence baseline.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [H](metric_data_requirements.md#h).

## C7 Product design intelligence

UC-02 and UC-03. Use mapped mechanics, rarities and archetypes to frame design questions. Unobserved cards can have collection, casual or out-of-scope competitive value. See C1-007, C1-008 and C5-012 for additional design measures.

### C7-001

**Staple Card Concentration** — How concentrated is deck space among staples? Sum squared all-field identity copy shares within eligible deck cohort using declared identity grain.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k).

### C7-002

**Usage by Rarity** — Which rarities occupy competitive deck space? Sum mapped card quantities by rarity / all eligible quantities with verified rarity.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c).

### C7-003

**Unobserved Eligible Card Share** — How much of the eligible card pool is unobserved? Eligible catalog identities absent in observed eligible decks / corresponding eligible catalog identities.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [L](metric_data_requirements.md#l).

### C7-004

**Average Price by Card Type** — What are comparable price levels by category? Sum eligible C3-001 by mapped category / count comparable priced printings in category.

Inputs [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).

### C7-005

**Card Performance Lift** — Which cards over-index among ranked decks? C1-006 / C1-001 evaluated on matched events with adequate full-field deck coverage and same identity rules.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [J](metric_data_requirements.md#j), [S](metric_data_requirements.md#s).

### C7-006

**Usage by Card Mechanic** — How is usage distributed across mechanics? Copies with verified mechanic tag / all mechanic-mapped eligible copies. Multi-tag shares may overlap.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c).

### C7-007

**New Archetype Formation** — Which persistent builds may warrant new labels? Identify recurring clusters not matching versioned known archetypes, with configured persistence and analyst review.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [S](metric_data_requirements.md#s), [H](metric_data_requirements.md#h).

### C7-008

**Mechanic Adoption** — How broadly do mechanics spread after introduction? Eligible decks containing at least one tagged card / eligible decks with assessable mechanic coverage, by introduction-relative window.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### C7-009

**Product Design and Competitive Diversity Analysis** — How do mechanic and set adoption relate to diversity? Compare mechanic adoption and B4-007 across matched formats and release periods, with mix-adjusted estimates and uncertainty.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [S](metric_data_requirements.md#s), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

## C8 Measurement coverage

UC-01, UC-02 and UC-03. Use coverage ratios to qualify KPI outputs. Deck presence can be assessed independently of deck completeness. A rank subset used for H1 inspection has unverified finality.

### C8-001

**Decklist Coverage** — How much of the eligible field has any decklist? Eligible standings with available decklists / eligible standings, including standings without lists.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [J](metric_data_requirements.md#j).

### C8-002

**Price Coverage** — How much of the deck can be priced? Entry coverage = entries with applicable prices / required entries. Quantity coverage = quantities on priced entries / total required quantity.

Inputs [T](metric_data_requirements.md#t), [D](metric_data_requirements.md#d), [K](metric_data_requirements.md#k), [C](metric_data_requirements.md#c), [V](metric_data_requirements.md#v).
