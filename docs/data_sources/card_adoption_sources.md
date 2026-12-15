# Focused card data source confirmation

**Phase 1.3** enables bounded private Portfolio v1 research under an explicit local policy. See the [execution, dashboard and real model guide](../private_research.md). Earlier retention and synthetic results below describe their original scope.

The scope review on 13 December 2026 used official public pages and existing [H1 profiling evidence](limitless_data_quality.md). Phase 0.2.3 added a bounded live feasibility check documented below. H1 covers ten events, with 446/446 online and 0/33 in-person standings carrying usable lists. All 446 available H1 lists passed the applicable 60-card quantity check. Completion was unverified, and 11,325 entries yielded 525 source printing keys.

## Limitless capabilities

Play serves observed tournament data. The main site's Card Database is a separate surface from Play's documented API.

| Capability | Verified H1 | Documented Play API | Main website or unresolved access |
| --- | --- | --- | --- |
| Scheduled event date and format | Present | Tournament listing and details; date is scheduled | No additional source needed. |
| Online or in-person mode | Verified from detail field | Details example includes isOnline | Keep unknown where absent. |
| Decklist availability | Verified at standing grain | Optional and game-specific in standings | Main tournament decklists form a separate population. |
| Card set code, collector number, quantity, name | All four observed in H1 | Game-specific decklist is documented. The reviewed public API pages do not specify these four Pokémon entry fields as a formal schema. | Card pages display names and printed identifiers. |
| Historical pagination | H1 selected a single listing page | page and limit documented, with game and format filters. Seven Phase 0.2.3 probes reached July 2025. Date filters and stable cursor are undocumented. | Full coverage, stability across repeated requests, and the earliest accessible date remain unverified. |
| Set name and release date | Unavailable in H1 | No documented catalog endpoint | Set index displays labels and dates where available. Release kind, region and platform require verification. |
| Complete set card inventory | Unavailable in H1 | No documented catalog endpoint | Set pages and counts are visible. Completeness for the intended card pool and an authorized export remain unverified. |
| EUR and USD card prices | Unavailable in H1 | No documented price endpoint | Card pages can display Cardmarket EUR and TCGplayer USD with affiliate links. Source describes daily refresh. |
| Price update timestamps | Unavailable in H1 | No documented price endpoint | Per-observation update timestamps and an authorized history export were unverified. The reviewed card page labels a Price History section. |

Sources: [Play developer introduction and authentication](https://docs.limitlesstcg.com/developer.html), [tournament routes](https://docs.limitlesstcg.com/developer/tournaments.html), [games](https://docs.limitlesstcg.com/developer/games), [set index](https://limitlesstcg.com/cards), [card database overview](https://limitlesstcg.com/limitless-card-database), [representative set page](https://limitlesstcg.com/cards/SCR), and [representative card page](https://limitlesstcg.com/cards/SCR/114).

The Play submission instructions permit certain English Trainer/Energy entries to be resolved by name when a PTCGL ALT identifier is removed, and describe replacing some ALT entries with a regular version. This establishes that submission workflows can resolve or substitute identifiers. It does not establish whether explicit identifiers survive import and serialization unchanged across all lists, or whether the output always uses a representative printing. Label the tuple as the recorded Limitless printing and ask the provider to clarify. A recorded printing cannot establish physical ownership or purchase. [Play submission guide](https://docs.limitlesstcg.com/player/decklists.html)

## Complementary sources

| Candidate | Access and authentication | Compatibility, restrictions and effort | Decision |
| --- | --- | --- | --- |
| Limitless Play | Official public tournament REST routes generally need no key. Deck categorization rules are the documented exception. Rate headers apply. | Already normalized. Pagination, retention conditions and actual historical access need verification. Low incremental integration effort after approval. | Primary decklist source. |
| Limitless Card Database | Public HTML for manual review. No documented public catalog API, export, or associated authentication flow found in the reviewed official materials. | Same visible set notation is promising, but coverage and reuse are unverified. Integration effort depends on an authorized interface. | Ask for authorization or export. Avoid automated HTML collection. |
| TCGdex | Public v2 REST endpoints and language selection, no API key. Set objects expose set ID, name, releaseDate, card counts and member list. Card objects expose set ID and string localId. | Catalog repo states MIT and needs license notice preservation where applicable. Verify third-party assets and marketplace terms separately. Coverage varies and completeness must be checked per language and set. Optional price fields include currency and last-fetched values. The reference types for timestamp and unit differ from its example, so verify their contract before use. FAQ warns of shared price mappings across printings. Low-to-moderate effort for catalog metadata with a small reviewed mapping. | Preferred second source. Begin with English metadata only. |
| Pokémon official | Public card database, expansion pages and press releases for manual reference. | Verify region, release kind, dates and catalog membership. Site terms restrict database downloading and commercial use. Low effort for spot verification. | Verification reference only. |
| Cardmarket-derived EUR | Prefer the optional TCGdex field if authorized and verified. Cardmarket says it is not accepting API-access applications. Its public Pokémon Price Guide could not be verified in this review. | Check product mapping, currency, foil/condition, timestamp semantics, missing prices and reuse rights. Moderate effort, especially for history. | Optional. No separate primary collector. |

References: [TCGdex REST set](https://tcgdex.dev/rest/set), [REST card](https://tcgdex.dev/rest/card), [pricing schema](https://tcgdex.dev/reference/card#pricing), [FAQ](https://tcgdex.dev/faq), [database license](https://github.com/tcgdex/cards-database#licenses), [Pokémon expansions](https://www.pokemon.com/us/pokemon-tcg), [Pokémon terms](https://www.pokemon.com/us/terms-of-use/) and [Cardmarket API policy](https://help.cardmarket.com/en/cardmarket-api). Do not add pokemontcg.io as a core source.

Join exact (game, reviewed source set code, raw collector-number string) to the exact (language/edition, catalog set ID, localId). Start with an explicitly reviewed source-code to catalog-ID mapping with evidence, version and scope. Preserve leading zeros, suffixes and original strings. Where two sources use different numbering, require a reviewed exact exception supported by provider evidence or leave the row unmatched. Record match, ambiguity, and unmatched counts by set. Use neither name fallback nor reprint collapsing. Verify inventory membership and scope independently before scoring utilization.

## Usage decision and permission draft

Play documents anonymous access and analytical use cases. Its terms and privacy policy address platform use and submitted content. This review found no explicit grant covering this project's persistent local database retention or redistribution. Existing bounded H1 inspection remains within its previously documented scope. New temporary processing, retention duration, commercial use, public aggregate reporting and raw redistribution each require their own scope confirmation. Removing player identity from the analytical layer reduces exposure but does not confer storage rights. Raw standings can still carry personal fields. The real H1 ingestion gate remains closed. [Play terms](https://play.limitlesstcg.com/tos) · [Play privacy](https://play.limitlesstcg.com/privacy)

The developer confirmed that authenticated access is unnecessary for the documented public endpoints used here. For this private, non-commercial project, ordinary bounded read-only feasibility probes may process responses temporarily in memory, subject to provider terms and rate limits. The persistent-storage gate does not govern that activity. Bulk collection, durable historical retention, public redistribution and commercial use are separate decisions. The permission draft remains available for unresolved uses and printing semantics. It is not a prerequisite for the scoped feasibility probes.

**Draft for developer review. Unsent.** [Official contact page](https://limitlesstcg.com/contact)

> Hello Limitless team, I’m building an independent, non-commercial Pokémon TCG portfolio demo showing aggregate card and expansion-set adoption. May I use your documented Play API for a bounded pilot of up to 300 accessible Standard tournaments across three to six months? Please confirm whether temporary processing, local database storage of normalized observations, and historical retention are permitted, and which duration, deletion, rate-limit and attribution conditions apply. The analytical layer excludes player names, IDs and countries. I would like to publish aggregate charts and code while keeping raw responses and decklists private. Are those aggregates permitted, and would a later retailer-facing commercial use require separate permission? Do you offer an authorized catalog API or export for set and printing metadata? Finally, does Play preserve explicit submitted Pokémon set codes and collector numbers or normalize them, including name-only and ALT entries? Thank you.

## H2 pilot design

After permission, target a contiguous UTC window of roughly three to six months and up to 300 accessible observations. Start with online Standard and capture weekly counts, roll up sparse cohorts monthly with explicit coverage, and include recent release cycles. Use documented pagination, record query/page boundaries and stop at the date boundary, cap, exhaustion, or access/rate stop. Verify accessible range, cross-page duplication and gaps before expanding. Record the sampling frame and any events omitted after reaching the cap. Account for listing time drift and distinguish scheduled date, observation timestamp, physical release, platform availability and legality. Compare matched format, mode and observation policy, and show denominators and coverage per period. Choose the online availability anchor for online release-relative reporting where verified. Preserve unknown completion and never require rank for observed composition. The accessible cohort is not representative of the global or physical retail market. No H2 data was acquired here.

## Phase 0.2.3 live feasibility results

On 13 December 2026 the investigation issued **18 of the 20 allowed requests**, all GET and all HTTP 200. The requests used the documented endpoints without retry, redirect, authentication or new standings calls. Responses were processed in memory. The existing H1 acquisition `20261210T142049Z-f8e714e7` and normalization execution `20261211T141902Z-9fb76d59` supplied local printing keys. All 100 files under the H1 acquisition and its interim tree matched their preflight hashes after the probes. The main MongoDB collection counts, infrastructure documents, collection definitions and indexes had the same fingerprint before and after the probes.

### Limitless Play pagination

Each request used `https://play.limitlesstcg.com/api/tournaments` with `game=PTCG&format=STANDARD&limit=50&page=<page>`. The reference documents 50 as the default result size and does not specify a maximum. Response headers advertised 50 requests per 300 seconds, showing 46–49 remaining and 297–300 seconds to reset across these probes. These are server-reported values, which did not decrease monotonically. [Endpoint reference](https://docs.limitlesstcg.com/developer/tournaments.html)

| Page | Status | Rows | Earliest scheduled start, UTC | Latest scheduled start, UTC |
| ---: | ---: | ---: | --- | --- |
| 1 | 200 | 50 | 2026-12-09 21:00 | 2026-12-13 08:30 |
| 2 | 200 | 50 | 2026-12-05 09:00 | 2026-12-09 20:10 |
| 5 | 200 | 50 | 2026-11-23 01:00 | 2026-11-26 23:00 |
| 10 | 200 | 50 | 2026-11-03 23:00 | 2026-11-07 18:00 |
| 20 | 200 | 50 | 2026-09-29 18:00 | 2026-10-02 15:00 |
| 50 | 200 | 50 | 2026-05-31 11:30 | 2026-06-05 16:30 |
| 100 | 200 | 50 | 2025-07-28 02:00 | 2025-08-03 13:00 |

All 350 listings reported Pokémon TCG Standard and valid scheduled dates. Dates were nonincreasing within every page, and the sampled page ranges descended without overlap. There were 350 distinct event IDs and zero duplicates within or across the seven pages. The spot checks establish historical listing reach beyond six months. Unprobed pages can contain gaps, moving pagination can shift boundaries, and a listing cannot establish finality or usable online decklist coverage. A 300-observation pilot spanning three to six months would need a stratified selection across the window, with a separate discovery budget and observed eligible-deck denominators.

### TCGdex mapping and matching

All 11 requests used `https://api.tcgdex.net/v2/en`. The requests were `/sets`, `/sets/{id}` for the five table rows, and `/cards/{id}` for `sv06-167`, `sv07-142`, `sv08-191`, `sv09-159` and `sv10-182`. The English index returned 221 entries and each selected set ID appeared once. The mapped expansion names agree with the Limitless set index. These five sets cover 205 H1 keys and release dates from May 2024 to May 2025. [Limitless set index](https://limitlesstcg.com/cards) · [TCGdex set API](https://tcgdex.dev/rest/set) · [TCGdex field reference](https://tcgdex.dev/reference/set)

| Limitless → TCGdex | Expansion | Catalog release date | Listed / total / official | H1 tested | Exact | Unmatched |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| TWM → sv06 | Twilight Masquerade | 2024-05-24 | 226 / 226 / 167 | 52 | 27 | 25 |
| SCR → sv07 | Stellar Crown | 2024-09-13 | 175 / 175 / 142 | 19 | 13 | 6 |
| SSP → sv08 | Surging Sparks | 2024-11-08 | 252 / 252 / 191 | 40 | 20 | 20 |
| JTG → sv09 | Journey Together | 2025-03-28 | 190 / 190 / 159 | 39 | 22 | 17 |
| DRI → sv10 | Destined Rivals | 2025-05-30 | 244 / 244 / 182 | 55 | 30 | 25 |
| **Total** | | **5/5 dates** | **1,087 / 1,087 / 841** | **205** | **112** | **93** |

- **54.63% exact match rate.** Join on game, reviewed set mapping and exact collector-number string. There were zero ambiguous matches, duplicate card IDs, duplicate within-set local IDs, or exact-name discrepancies among matched rows. The other 320 H1 keys belong to sets outside the probe.
- All 93 misses had a numeric-equivalent catalog candidate in the same set. That diagnostic used integer comparison on digit-only strings and did not add matches or establish equivalence. Leading zeros, suffixes and original keys were preserved. Exact missed collector numbers are in the Git-ignored `data/processed/source_feasibility/phase-0.2.3-identifier-exceptions.json` report. A future mapping must verify proposed pairs against independent evidence and reject collisions before adoption.
- All 1,087 listed cards had an ID, string `localId` and name. Every set's inventory length matched its `cardCount.total`. The provider describes `cardCount.official` as the printed set denominator. Internal agreement does not establish a complete, edition-specific, legal-at-date inventory. Catalog release dates have no independent region or platform verification in this probe.
- The five card detail responses agreed with their set-level identities. All five supplied a numeric Cardmarket price field with EUR and an `updated` string. The provider documents it as a fetch time. This targeted sample cannot establish population coverage, quote history or exact price attribution across variants. [Card reference](https://tcgdex.dev/reference/card#pricing) · [Pricing caveats](https://tcgdex.dev/faq)

| Decision | Outcome and reason |
| --- | --- |
| Limitless historical acquisition | **CONDITIONAL GO.** Listing reach supports a pilot design. Establish eligible decklist coverage and approved persistence before historical acquisition. |
| TCGdex catalog enrichment | **CONDITIONAL GO.** The five set mappings and metadata are usable for scoped enrichment. Validate authority, completeness and release semantics before utilization or release-relative analytics. |
| Deterministic identifier matching | **CONDITIONAL GO.** Safe for verified exact matches. The 54.63% yield is insufficient for blanket printing enrichment. |
| Optional price integration | **UNRESOLVED.** Fields exist on five targeted cards. Variant attribution, historical comparability and reuse need separate verification. |
| Real-data retention and storage | **UNRESOLVED.** Earlier decision superseded for minimized private Portfolio v1 only. |

Keep Limitless source-printing and set-code analytics independent of catalog joins. The smallest next implementation is an offline, set-scoped verification of a few padding candidates with collision and inventory checks, using documented examples or synthetic tests. Keep mismatches explicit and keep pricing outside the core pipeline.

Phase 0.2.4 subsequently verified 93 padding matches across the five reviewed sets. The exact-only result above remains the original Phase 0.2.3 baseline. [Reviewed matching rules and focused acquisition client](../architecture/focused_card_acquisition.md)

The Portfolio Dataset v1 delivery preflight stopped before real acquisition because private persistent storage remains unresolved. H1 matching results remain historical evidence. Current coverage is in the private catalog report. [Delivery and retention status](../architecture/portfolio_delivery_validation.md)
