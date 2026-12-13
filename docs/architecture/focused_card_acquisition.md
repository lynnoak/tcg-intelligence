# Focused card acquisition and identifier matching

Phase 0.2.4 adds small read-only Limitless Play and English TCGdex clients, deterministic historical planning, in-memory composition filtering, and a reviewed enrichment contract. The existing normalized printing entities, pipeline and MongoDB schema remain the persistent engineering foundation. The new pilot CLI reports aggregate counts. It does not archive source responses or write MongoDB.

## Verified collector-number rule

Within the five reviewed English international expansion mappings, try exact string identity first. For an unmatched unpadded ASCII number of fewer than three digits, left-pad it to three digits for the candidate TCGdex localId. Require one candidate across all numeric-equivalent catalog entries, one source identifier at that numeric value, one catalog card ID, and an exact observed card-name agreement without conflicting labels. Reject ambiguous candidates and contradictory labels. Missing name evidence leaves a padding candidate unmatched. The matcher never pads alphanumeric identifiers. Both original strings remain in the result. A recorded printing describes source attribution and cannot establish ownership or purchase.

The five representatives below were checked against Limitless's independent public card database and TCGdex set inventory, with an additional Pokémon publisher checklist check for Surging Sparks. The rule is scoped to the five mapped sets and verified English edition. [Official Surging Sparks checklist](https://www.pokemon.com/static-assets/content-assets/cms2/pdf/trading-card-game/checklist/ssp_web_cardlist_en.pdf#page=1)

| Reviewed mapping | Representative printing | H1 tested | Exact | Verified padding |
| --- | --- | ---: | ---: | ---: |
| TWM → sv06 | [Grookey 14 → 014](https://limitlesstcg.com/cards/TWM/14) | 52 | 27 | 25 |
| SCR → sv07 | [Applin 12 → 012](https://limitlesstcg.com/cards/SCR/12) | 19 | 13 | 6 |
| SSP → sv08 | [Paldean Tauros 18 → 018](https://limitlesstcg.com/cards/SSP/18) | 40 | 20 | 20 |
| JTG → sv09 | [Magmortar 21 → 021](https://limitlesstcg.com/cards/JTG/21) | 39 | 22 | 17 |
| DRI → sv10 | [Shaymin 10 → 010](https://limitlesstcg.com/cards/DRI/10) | 55 | 30 | 25 |
| Total | | **205** | **112** | **93** |

Five live TCGdex GETs returned HTTP 200. No Limitless data API requests or new standings reads occurred. Exact-only coverage was 112/205. The reviewed rule resolved 93 additional keys with matching names and no ambiguous, contradictory or unmatched records in scope. The other 320 H1 keys and untested editions remain outside this result. Existing H1 raw/interim artifacts (100 files) and the guarded main database fingerprint matched before and after the probe. [Phase 0.2.3 baseline](../data_sources/card_adoption_sources.md#phase-023-live-feasibility-results)

The enrichment result carries source set code, catalog ID, set name, release date, observed English inventory count and its meaning, original and catalog numbers, resolved card ID and name, match status/method, edition and both provenance URLs. An unresolved link leaves catalog fields empty. Source analytics still use original printing and set keys. If catalog persistence is approved, `card_sets` needs only provider/game/source set, catalog ID and edition, label, evidence-qualified release date, inventory count with its semantics, and mapping/source provenance. Store no gameplay-equivalence graph or price data in this phase.

## Historical sampling and request safety

Use a half-open UTC window up to 184 days and ISO Monday weeks. Discover from page 1 using 50 Pokémon Standard listings per page. Check date order across page boundaries and reject duplicate identifiers with changed dates. Stop at exhaustion, a page below the lower boundary, or the configured page/request budget. The in-memory plan retains the next page, validated candidates and duplicate state. A caller can resume it with a new request budget. CLI runs do not serialize real listing state. A fresh process starts discovery again. Moving pages can still omit events. The CLI reports scanned, partial and unscanned weeks and only observes events after complete discovery.

Within each week, rank candidate IDs by SHA-256 of the fixed seed and ID, then take ranks round-robin across weeks up to the configured per-week and overall caps. The default targets up to 10 per UTC week and at most 300 overall, about 260 for 26 full weeks. Mode is verified from detail after selection because listings do not reliably supply it. Skip in-person, unknown-mode and changed-detail candidates, and disclose uninspected and ineligible results. There is no replacement. Each online candidate receives at most one standings observation. Retain structural and positive-quantity validation, original printing strings and the expected 60-card deck-size check. Report missing lists separately from ineligible lists and eligible deck counts. This supports observed composition with unknown completion. The size check does not establish legality. The minimized records exclude player name, ID, country and rank.

The clients use explicit timeouts, shared per-attempt accounting, bounded transient retries and server-directed waits. They honor Retry-After and exhausted documented Limitless rate headers, stop the provider on access denial, and avoid redirect following. Logs and aggregate output omit response bodies and event identifiers. The phase uses one narrow HTTP helper and two fixed provider clients. [Limitless routes](https://docs.limitlesstcg.com/developer/tournaments.html) · [Limitless rate guidance](https://docs.limitlesstcg.com/developer.html) · [TCGdex REST sets](https://tcgdex.dev/rest/set)

## Future H2 commands

These examples were not executed in this phase. The first is listing-only. The second additionally checks sampled detail and online standings in memory. Confirm the scope for a larger historical run before use.

```powershell
uv run --offline python scripts/plan_card_acquisition.py --live --start 2026-06-13 --end 2026-12-13 --weekly 10 --maximum 300 --seed 2026 --max-pages 60 --request-budget 70
uv run --offline python scripts/plan_card_acquisition.py --live --start 2026-06-13 --end 2026-12-13 --weekly 10 --maximum 300 --seed 2026 --max-pages 60 --request-budget 700 --observe
```

The phase 0.2.3 trajectory suggests roughly 50 discovery pages to reach mid-June, subject to listing density and run date. At most 260 detail and 260 standings calls for 26 full weeks gives about 570 requests before retries. With the hard 300 selection cap and 60-page allowance, the upper planning estimate is 660 ordinary requests plus retries. Discovery and observation are separate workflow options and the second command repeats discovery. Space requests according to provider quotas. Stop if pagination does not reach the date boundary rather than treating a partial scan as a complete sample.

Persisting historical responses, archival checkpoints or real normalized business records remains conditional on the applicable storage conditions. The existing real-data MongoDB retention gate stays in place. Optional pricing and production analytics remain deferred.
