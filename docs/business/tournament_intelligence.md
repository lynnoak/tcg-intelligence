# Tournament Intelligence

Use one eligible snapshot per tournament and keep all available standings, including rows with null placement and unclassified archetypes. The default analytical grain is the event or standing aggregated by game, provider, format, mode and UTC period, with organizer, event-size bin and archetype as applicable. Counts are events, participant-events or unique people as specified. Shares are proportions. Growth is (current − prior) / prior, undefined if prior is zero or coverage is incomparable. Recompute from underlying units for rollups. Show numerator, denominator and coverage for ratios, and event volume for distributions. Ranked results require independently verified completion, valid rank and a declared tie policy. Conversion across small events can be inflated by automatic access to Top N. Compare event size strata or use a declared minimum event size and show exclusions.

The question describes intended decision context. Each calculation defines the numerator and denominator where applicable. Counts, sums and quantiles have no ratio denominator unless stated. An empty or invalid denominator is undefined. Publish denominators and applicable exclusions by cohort. Set minimum sample sizes, lookback, thresholds and confidence policy during validation by decision and cohort. These are configurable design parameters. See the [catalog](kpi_catalog.md), [field matrix](metric_data_requirements.md) and [quality rules](data_quality_guardrails.md).

## B1 Ecosystem scale

UC-01. Use counts or distributions to guide event capacity and calendar decisions. Publish valid-count coverage and comparable window evidence. Unique players require an identity mapping and permission.

### B1-001

**Tournament Volume** — How many events were observed? Count distinct eligible tournament keys.

Inputs [T](metric_data_requirements.md#t).

### B1-002

**Total Participation** — How large is observed participation? Sum valid reported participant counts across eligible events. Unit is participant-events.

Inputs [T](metric_data_requirements.md#t), [N](metric_data_requirements.md#n).

### B1-003

**Average Tournament Size** — How large is the average event? B1-002 / count eligible events with valid participant counts. Unit is participants per event.

Inputs [T](metric_data_requirements.md#t), [N](metric_data_requirements.md#n).

### B1-004

**Median Tournament Size** — What is typical event size? Median valid event participant count. Unit is participants.

Inputs [T](metric_data_requirements.md#t), [N](metric_data_requirements.md#n).

### B1-005

**Tournament Size Distribution** — Which event sizes dominate? Count events per configured size bin / events with valid counts. Publish counts and proportions.

Inputs [T](metric_data_requirements.md#t), [N](metric_data_requirements.md#n).

### B1-006

**Large Event Share** — How prevalent are large events? Events with valid counts at or above configured size / events with valid counts.

Inputs [T](metric_data_requirements.md#t), [N](metric_data_requirements.md#n).

### B1-007

**Tournament Growth Rate** — Is observed event volume changing? Relative change in B1-001 between comparable consecutive windows.

Inputs [T](metric_data_requirements.md#t), [H](metric_data_requirements.md#h).

### B1-008

**Participation Growth Rate** — Is participant-event volume changing? Relative change in B1-002 between comparable consecutive windows.

Inputs [T](metric_data_requirements.md#t), [N](metric_data_requirements.md#n), [H](metric_data_requirements.md#h).

### B1-009

**Unique Active Players** — How many observed individuals competed? Count distinct permitted stable player keys with an eligible participation in window.

Inputs [T](metric_data_requirements.md#t), [I](metric_data_requirements.md#i).

### B1-010

**Active Player Growth Rate** — Is the observed player pool growing? Relative change in B1-009 across comparable windows.

Inputs [T](metric_data_requirements.md#t), [I](metric_data_requirements.md#i), [H](metric_data_requirements.md#h).

## B2 Player engagement and retention

UC-01. Use cohort curves to guide engagement reviews. Player/event/time grain requires continuous lookback and follow-up. Left censoring limits first-observed claims, right censoring limits retention, and gaps can mimic inactivity. Use suppressed or undefined cells where cohort sizes are inadequate.

### B2-001

**Weekly Active Competitive Players** — How many players competed each week? B1-009 by complete ISO week in UTC.

Inputs [T](metric_data_requirements.md#t), [I](metric_data_requirements.md#i), [H](metric_data_requirements.md#h).

### B2-002

**Monthly Active Competitive Players** — How many players competed each month? B1-009 by complete UTC calendar month.

Inputs [T](metric_data_requirements.md#t), [I](metric_data_requirements.md#i), [H](metric_data_requirements.md#h).

### B2-003

**Participation Frequency** — How often do observed players compete? Distinct player-event participations / distinct active player keys in window.

Inputs [T](metric_data_requirements.md#t), [I](metric_data_requirements.md#i), [H](metric_data_requirements.md#h).

### B2-004

**Newly Observed Player Rate** — How much of the observed pool is new to the dataset? Active players first seen in window / active players with adequate lookback.

Inputs [T](metric_data_requirements.md#t), [I](metric_data_requirements.md#i), [H](metric_data_requirements.md#h).

### B2-005

**Repeat Participation Rate** — How common is repeat play? Players in at least two distinct events / active players in the same window.

Inputs [T](metric_data_requirements.md#t), [I](metric_data_requirements.md#i), [H](metric_data_requirements.md#h).

### B2-006

**30-Day Repeat Participation Rate** — Do observed entrants return within 30 days? First-observed cohort members with another distinct event within 30 days / members with full 30-day follow-up.

Inputs [T](metric_data_requirements.md#t), [I](metric_data_requirements.md#i), [H](metric_data_requirements.md#h).

### B2-007

**Player Reactivation Rate** — How often do previously observed players return after a gap? Prior players returning during window after configured observed inactivity / prior players eligible to reactivate at window start.

Inputs [T](metric_data_requirements.md#t), [I](metric_data_requirements.md#i), [H](metric_data_requirements.md#h).

### B2-008

**Highly Engaged Player Share** — How many observed players attend frequently? Players with at least the configured number of distinct events / active players in window.

Inputs [T](metric_data_requirements.md#t), [I](metric_data_requirements.md#i), [H](metric_data_requirements.md#h).

### B2-009

**Player Cohort Retention** — Do players return in later periods? Distinct cohort players observed at period offset / cohort members with fully observed follow-up.

Inputs [T](metric_data_requirements.md#t), [I](metric_data_requirements.md#i), [H](metric_data_requirements.md#h).

## B3 Format, channel and organizer performance

UC-01. Use format, organizer and channel breakdowns for event planning. Report missing group keys and concentrate only across comparable cohorts. Locations require verified event geography.

### B3-001

**Events by Format** — Which formats are offered? Count distinct events by verified format.

Inputs [T](metric_data_requirements.md#t), [F](metric_data_requirements.md#f).

### B3-002

**Participation Share by Format** — Which formats draw participation? Reported participants for format / reported participants across known formats in same scope.

Inputs [T](metric_data_requirements.md#t), [F](metric_data_requirements.md#f), [N](metric_data_requirements.md#n).

### B3-003

**Format Growth Rate** — Which formats are growing? Relative change in B3-001 per format in comparable windows.

Inputs [T](metric_data_requirements.md#t), [F](metric_data_requirements.md#f), [H](metric_data_requirements.md#h).

### B3-004

**Online and In-Person Event Share** — What is the channel mix? Events in mode / events with verified event mode. Show unknown mode separately.

Inputs [T](metric_data_requirements.md#t), [M](metric_data_requirements.md#m).

### B3-005

**Participation by Event Mode** — What volume does each channel draw? Sum valid participant counts by mode, including unknown as separate bucket.

Inputs [T](metric_data_requirements.md#t), [M](metric_data_requirements.md#m), [N](metric_data_requirements.md#n).

### B3-006

**Events per Organizer** — Who supplies events? Count eligible events by provider-scoped organizer key.

Inputs [T](metric_data_requirements.md#t), [O](metric_data_requirements.md#o).

### B3-007

**Average Event Size by Organizer** — How large are organizer events? Sum valid participants for organizer / organizer events with valid counts.

Inputs [T](metric_data_requirements.md#t), [O](metric_data_requirements.md#o), [N](metric_data_requirements.md#n).

### B3-008

**Active Organizers** — How many organizers supplied events? Distinct known organizer keys with at least one event in window.

Inputs [T](metric_data_requirements.md#t), [O](metric_data_requirements.md#o).

### B3-009

**Organizer Concentration** — How concentrated is event supply? Sum squared organizer event shares among events with known organizers, on 0–1 scale.

Inputs [T](metric_data_requirements.md#t), [O](metric_data_requirements.md#o).

### B3-010

**Event Scheduling Patterns** — When are events scheduled? Count events by UTC weekday/hour and mode. Convert to local time only with verified timezone.

Inputs [T](metric_data_requirements.md#t), [M](metric_data_requirements.md#m).

### B3-011

**Tournament Country Distribution** — Where are events held? Count events by verified tournament country and show location coverage.

Inputs [T](metric_data_requirements.md#t), [G](metric_data_requirements.md#g).

### B3-012

**Tournament City Distribution** — Which cities host events? Count events by canonical city within verified country.

Inputs [T](metric_data_requirements.md#t), [G](metric_data_requirements.md#g).

### B3-013

**Regional Tournament Growth** — Where is observed event volume changing? Relative change in event count per verified region in comparable windows.

Inputs [T](metric_data_requirements.md#t), [G](metric_data_requirements.md#g), [H](metric_data_requirements.md#h).

### B3-014

**Regional Player Participation** — Where is participation concentrated? Sum valid participant-event counts by verified event region. This is event geography.

Inputs [T](metric_data_requirements.md#t), [G](metric_data_requirements.md#g), [N](metric_data_requirements.md#n).

## B4 Meta diversity and concentration

UC-01 and UC-02. Use archetype distributions to monitor the field. Report classification coverage for every metric. Pool only compatible formats under a versioned taxonomy. Keep event and standings denominators visible.

### B4-001

**Archetype Diversity** — How many archetypes are observed? Count distinct classified archetype keys in eligible standings.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s).

### B4-002

**Overall Meta Share** — How common is each archetype? All eligible standings classified as archetype / all eligible standings with known archetype.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s).

### B4-003

**Top 8 Meta Share** — What archetypes reach Top 8? Classified standings of archetype at valid places 1–8 / classified standings at valid places 1–8.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j).

### B4-004

**Top 16 Meta Share** — What archetypes reach Top 16? Classified standings of archetype at valid places 1–16 / classified standings at valid places 1–16.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j).

### B4-005

**Winner Distribution** — What archetypes win events? Unambiguous rank-1 classified winners of archetype / all classified eligible winners.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j).

### B4-006

**Top 3 Archetype Concentration** — How much of the field do the leaders occupy? Sum three largest B4-002 shares within window, or all if fewer exist.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s).

### B4-007

**Herfindahl-Hirschman Index (HHI)** — How concentrated is the meta? Sum squared B4-002 proportions across individual archetypes. Scale is 0–1, with 1 for a single archetype and 1/k for k equal shares. Keep full categories before display grouping.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s).

### B4-008

**Shannon Entropy** — How evenly distributed are archetypes? Negative sum of p × ln(p) over positive B4-002 shares. Unit is nats.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s).

### B4-009

**Meta Shift** — How much did the mix change? Half the sum of absolute changes in B4-002 across the union of mapped archetypes. Zero-fill confirmed absence only.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [H](metric_data_requirements.md#h).

### B4-010

**Emerging Archetype Rate** — How much of the current mix is newly observed? Distinct current archetypes absent throughout configured comparable lookback / distinct current archetypes. Require stable classification.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [H](metric_data_requirements.md#h).

## B5 Competitive performance and balance

UC-01. Use ranked outcomes and uncertainty to prioritize balance investigation. Matchups require authorized pairings and verified result semantics. Observed performance can reflect player selection, field strength and event size. Report the game, field and sample sizes before comparisons.

### B5-001

**Top 8 Conversion Rate** — How often does an archetype reach Top 8? Archetype standings at valid places 1–8 / all eligible archetype standings with assessable placement within same events.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j), [N](metric_data_requirements.md#n).

### B5-002

**Top 16 Conversion Rate** — How often does an archetype reach Top 16? Archetype standings at valid places 1–16 / all eligible archetype standings within the same rank-assessable event cohort. Exclude ambiguous outcomes by explicit policy and disclose losses from the denominator.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j), [N](metric_data_requirements.md#n).

### B5-003

**Championship Conversion Rate** — How often does an archetype win? Unambiguous rank-1 archetype standings / all eligible archetype standings with assessable placement in the same events.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j), [N](metric_data_requirements.md#n).

### B5-004

**Archetype Performance Lift** — Which archetypes over-index in Top 16? B4-004 / B4-002, recomputing both on the same eligible event cohort and compatible classification rules. Unit is ratio.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j), [N](metric_data_requirements.md#n).

### B5-005

**Archetype Win Rate** — How often does an archetype win recorded matches? Sum verified wins / sum verified wins, losses and ties across eligible archetype standings. Validate bye and double-loss semantics first.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j), [R](metric_data_requirements.md#r).

### B5-006

**Archetype Draw Rate** — How often does an archetype draw? Sum verified ties / sum verified wins, losses and ties.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j), [R](metric_data_requirements.md#r).

### B5-007

**Performance Consistency** — How stable is observed performance across events? Interquartile range of event-level B5-002 for events with enough eligible archetype entries. Unit is percentage points.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j), [N](metric_data_requirements.md#n), [H](metric_data_requirements.md#h).

### B5-008

**Matchup Win Rate Matrix** — Which opposing archetypes win head-to-head? Wins for A against B / adjudicated A–B matches, with draws separately reported and byes excluded.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j), [X](metric_data_requirements.md#x).

### B5-009

**Matchup Advantage Analysis** — How large is head-to-head advantage? B5-008 minus configured neutral benchmark with clustered uncertainty and mirror matches handled explicitly.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j), [X](metric_data_requirements.md#x).

### B5-010

**Adjusted Archetype Performance** — How does field context relate to results? Model-based standardized win probability by archetype over a shared opponent, event and format mix. Report uncertainty.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j), [X](metric_data_requirements.md#x), [H](metric_data_requirements.md#h).

### B5-011

**Player Skill or Tournament Strength Adjusted Performance** — Does the performance signal survive adjustment for player and field strength? Estimate standardized archetype performance using lagged player and event strength features with time-held-out evaluation.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [J](metric_data_requirements.md#j), [X](metric_data_requirements.md#x), [I](metric_data_requirements.md#i), [H](metric_data_requirements.md#h).

## B6 Product release impact

UC-02. Use release-relative views for launch reviews. Pre-register equal or otherwise justified windows, identify concurrent releases and changes in format or coverage, and distinguish commercial release, competitive legality, online availability and region. Association alone does not establish causal impact.

### B6-001

**Post-Release Participation Growth** — Did participation change around release? Relative change in B1-002 after versus before the chosen release anchor.

Inputs [T](metric_data_requirements.md#t), [N](metric_data_requirements.md#n), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### B6-002

**Post-Release Tournament Growth** — Did event volume change around release? Relative change in B1-001 in matched pre/post windows.

Inputs [T](metric_data_requirements.md#t), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### B6-003

**Player Reactivation Around Release** — Did prior players return around release? Compare B2-007 in aligned pre/post windows, reporting both rates and difference.

Inputs [T](metric_data_requirements.md#t), [I](metric_data_requirements.md#i), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### B6-004

**Meta Diversity Change** — Did the meta diversify around release? Post-anchor B4-007 minus pre-anchor B4-007, with classified denominators shown.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### B6-005

**Archetype Turnover** — How much did the archetype roster change? Size of symmetric difference of matched pre/post archetype sets / size of union.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### B6-006

**Meta Stabilization Time** — When does the meta stop shifting rapidly? Elapsed days from release anchor to first sustained run of B4-009 below a configured threshold. Report right-censoring.

Inputs [T](metric_data_requirements.md#t), [S](metric_data_requirements.md#s), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### B6-007

**Interrupted Time-Series Analysis** — Did level or trend shift around release? Fit segmented time series on B1-002 and report estimated level and slope changes with seasonality and uncertainty.

Inputs [T](metric_data_requirements.md#t), [N](metric_data_requirements.md#n), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).

### B6-008

**Event Study of Product Releases** — How does activity evolve in event time around releases? Estimate relative-period deviations from a pre-event baseline with comparable cohorts. Test pre-trends and disclose concurrent changes.

Inputs [T](metric_data_requirements.md#t), [N](metric_data_requirements.md#n), [H](metric_data_requirements.md#h), [L](metric_data_requirements.md#l).
