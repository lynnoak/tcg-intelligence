# Limitless H1 profiling and data quality

## Verified scope and integrity

The offline run verified the original manifest and all 22 expected response files for `20261210T142049Z-f8e714e7`. All 22 requests recorded HTTP 200. The acquisition began at `2026-12-10T14:20:49.037249Z`. The two discovery routes and ten details/standings route pairs matched their relative file paths and selected tournament IDs. The manifest and original response hashes were rechecked after profiling. There were no missing or duplicate archived response entries.

The historical recount matched every reference from Phase 0.2.1: 10 events, 7 online and 3 in person, 479 reported participants, 128 expected and observed Top 16 standings, 97 available lists and 31 unavailable, 97 lists totaling 60 cards, 2,407 Top 16 entries, 324 names and 342 set/collector-number pairs. Full standing count equaled reported participants in every event. There were no duplicate listing IDs, exact duplicate standing rows within a snapshot, duplicate valid ranks within an event, or missing expected Top 16 positions.

## Decklist and standing coverage

All percentages below use observed standing rows as the denominator. Top cohorts select positive integer ranks through the cutoff and have unverified event finality.

| Cohort | Observed standings | Available | Missing field / explicit null | Available % |
| --- | ---: | ---: | ---: | ---: |
| All | 479 | 446 | 8 / 25 | 93.11% |
| Top 8 | 79 | 56 | 8 / 15 | 70.89% |
| Top 16 | 128 | 97 | 8 / 23 | 75.78% |
| Top 32 | 173 | 140 | 8 / 25 | 80.92% |
| Online | 446 | 446 | 0 / 0 | 100% |
| In person | 33 | 0 | 8 / 25 | 0% |
| Standard | 472 | 446 | 8 / 18 | 94.49% |
| Gym Leader Challenge | 7 | 0 | 0 / 7 | 0% |
| Under 16 reported participants | 48 | 33 | 8 / 7 | 68.75% |
| 16–31 reported participants | 39 | 21 | 0 / 18 | 53.85% |
| At least 32 reported participants | 392 | 392 | 0 / 0 | 100% |

Per-event and cross-cohort diagnostics are available only in the local outputs. No empty, invalid or incomplete lists occurred in H1. On all standings, 455/479 placements were valid positive integers, 479/479 source player identifiers were populated, and 454/479 archetype IDs were populated. The Top 16 corresponding counts were 128, 128 and 105 out of 128. Tournament venue fields were unavailable for 10/10 events. Player country, present on 460/479 rows, is a different attribute.

**High impact:** in this sample, decklist availability separates completely by event mode. The Top 16 subset also has a different event mix from full standings. No missingness mechanism is established. Use coverage by mode, event and rank before drawing card adoption or archetype conclusions. The 10 events do not represent the global competitive ecosystem.

## Pokémon deck evidence

All 446 available decklists were Standard and had 60 cards by quantity. This tests observed quantity only. No format legality was verified. The 11,325 entries consist of 4,246 Pokémon, 5,981 Trainer, and 1,098 Energy entries. All carried a positive integer quantity, a nonempty name, a set code and a string collector number. No dedicated card ID or price was observed. No category array was empty. There were no duplicate source-printing tuples within a deck. Future validation must distinguish absent categories, malformed entries, quantity failures, expected size by verified format, and independently established legality.

The full sample contained 525 provider/game/set/number candidate printings and 489 exact names. Thirty-four names mapped to more than one candidate printing. None of the candidate printings had multiple observed names. These are associations in one source and game. Preserve collector numbers as strings with original case, leading zeros and suffixes.

## Source comparisons and completion

Listing and detail shared six comparable fields across 10/10 pairs: title, game, format, scheduled date, participant count and organizer ID. No differences were observed. Event mode and platform were detail-only in H1. There was no comparable status field. A later source difference could reflect an update between requests and should retain both observations.

Completion was unverified for all ten events. One scheduled start was after collection even though standings existed. Configured phases and round counts do not measure progression. No verified registration state, actual start, actual end, completion or cancellation evidence was available. This blocks final-results eligibility for Dataset B and placement-based final deck metrics for Dataset C. Exploratory ranks remain useful if labeled observed.

Record-level shapes differed: two fingerprints across ten detail responses and eight across ten standings responses. Detail shapes separate string versus null platform in H1. Standings shapes vary with optional decklist/archetype fields and nullable ranks, country and drop markers. These are differences within one acquisition, not temporal drift.

## Evidence and usage rights

The prior archived review documented anonymous API access and identified no prohibition on bounded local inspection. API-specific retention and redistribution rights remain unresolved. This run made no requests and used local evidence already retained under that scope. Keep original responses, detailed outputs and player-level data local. The review ZIP contains aggregate counts and structural documentation without raw records or observed identifier values. Such aggregates still require review before broader redistribution. [Prior terms findings](limitless_tcg.md#source-and-data-rights)

## Reproduce

```powershell
uv run --offline python scripts/profile_limitless_data.py --run-id 20261210T142049Z-f8e714e7 --retention-per-field 20000
```

The complete local run is `data/interim/limitless/20261210T142049Z-f8e714e7/profiling/20261211T123456Z-8bbdaf00/`. Each execution creates a new directory. At the default 10,000 per-field ceiling, the 11,325 card quantity observations exceeded exact quantile retention and some card key candidates were bounded. The 20,000 run completed with no reported limits and did not change the generic engine. The run manifest records both input and output hashes and the selected limits. [Field dictionary](limitless_data_dictionary.md) · [Proposed contract](../architecture/limitless_data_contract.md)

