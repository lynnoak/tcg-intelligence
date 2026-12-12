# Limitless observed data contract

Phase 0.2.2b.3.2 implements the verified subset in the [normalization mapping](../data_sources/limitless_normalization_mapping.md). Coherent tournament observation groups and their source references are emitted in the local execution manifest. Location, completion and cross-run player identity remain unresolved.

The reader is an offline extraction layer for the existing H1 manifest layout. It enforces run identity, source and endpoint inventory, HTTP success, exact relative response mappings, response hashes and basic extraction root shapes. It reads a single archived tournament listing page with an explicit game and selected details/standings responses. Paging, replay acquisition, cross-run reconciliation and provider-wide schema guarantees are outside this reader.

| Logical record | Root / extraction path | H1 records | Evidence |
| --- | --- | ---: | --- |
| Games | Array / `[*]` | 14 | Source records |
| Tournament listings | Array / `[*]` | 10 | Source records |
| Tournament details | Object / root | 10 | Source records |
| Standings | Array / `[*]` | 479 | Source records, event association from endpoint |
| Decklists | Standings / `[*].decklist` | 446 | Present non-null nodes, including malformed nodes when encountered |
| Deck-card entries | Category arrays / `[*].decklist.<category>[*]` | 11,325 | Raw array members and category context |
| Source printings | Derived distinct provider/game/set/number tuples | 525 | Same-run projection from card entries |

The provenance envelope stores provider, source game, acquisition run, endpoint, snapshot-relative path and SHA-256, source tournament ID when applicable, array position, concrete escaped JSON Pointer, and acquisition timestamp per response. Snapshot-local IDs hash the provider, run, snapshot path/hash, and pointer with unambiguous delimiters. They distinguish repeated records at different positions. They cannot establish stable cross-run standing or player identity. Relative paths and trusted manifests provide reproducibility without embedding developer-specific paths.

## Candidate identities

| Grain | Candidate tested | Observed result and limit |
| --- | --- | --- |
| List and detail | Source tournament ID, provider + ID, game + ID | Each 10/10 complete and unique within each endpoint. Proposed provider + game + ID scopes future use. |
| Standing | Tournament + source player ID | 479/479 complete and unique, with no duplicate excess. Source player ID alone has 47 duplicate excess across events. Privacy, stability, and alternative standing slots remain open. |
| Standing | Tournament + placement | 455/479 complete, 24 null, no duplicate excess among usable tuples. Rank is mutable and unsuitable as durable identity. Source standing ID was absent. |
| Deck | Snapshot-local standing + observed deck node | 446/446 distinct parent standings. No source deck ID/version was observed. Later submissions may change. |
| Card entry | Deck snapshot + category + array ordinal | Explicit three-component check found 11,325 distinct tuples and zero duplicate excess. Deck + ordinal alone collides across categories. Snapshot positions do not imply canonical card identity. |
| Source printing | Set + collector number, game + set + number, provider + game + set + number | 525 distinct at catalog grain across all three checks. Set + number on card occurrences has 10,800 duplicate excess, expected from reuse. Namespace expansion had no observable effect in H1. |

Every tested candidate is sample-level evidence. Explicit three- and four-component checks were performed in the source workflow while the generic key search retained its pair limit.

## Candidate relationships

| Parent → child | Matches / valid child records | Orphans / implied rows | Evidence basis |
| --- | ---: | ---: | --- |
| Listing → detail | 10/10 | 0 / 10 | Independent source IDs, observed one-to-one |
| Detail → standing | 479/479 | 0 / 479 | Extraction-derived event context, observed one-to-many |
| Standing → deck | 446/446 | 0 / 446 | Extraction-derived nesting, observed one-to-one among matched rows. Parent coverage 446/479. |
| Deck → entry | 11,325/11,325 | 0 / 11,325 | Extraction-derived nesting, observed one-to-many |
| Source printing → entry | 11,325/11,325 | 0 / 11,325 | Catalog derived from these same entries, observed one-to-many |

All assessed child rows had usable keys and maximum parent fan-out was one. Distinct inclusion and both child coverage ratios were 100% for these evaluated relations. The last join uses the set/number pair within this one provider/game scope. This is projection coverage. Independent enrichment or cross-provider integrity remains unverified.

## Proposed precedence and status

| Attribute | Preferred / fallback | Missing, conflict and time behavior |
| --- | --- | --- |
| Tournament ID, game | Both endpoints must agree / retain isolated observation with unresolved relation | Reject a normalized join on conflicting identity. Never synthesize source IDs. |
| Title, format, scheduled start | Details / listing | Use fallback for absent detail only after confirming equivalent meaning. Preserve explicit null separately. Retain both on conflict and use acquisition time and evidence of correction before promoting a later observation. |
| Reported participant count | Details / listing | Keep source count separate from observed standing count. Preserve both endpoint counts on conflict, and review timing or semantics before choosing a current view. |
| Organizer | Detail organizer ID and label / listing organizer ID only | Compare IDs before mapping. No fallback label inference. Version changed labels and preserve timestamps. |
| Online mode, platform, visibility, phase configuration and submission flag | Details / no verified listing fallback | Preserve absent/explicit-null states. Do not infer platform or venue from title or player data. |
| Status and geography | Verified external or future documented evidence / unknown | Preserve confidence and timestamp even for corrections. Scheduled dates and standings do not prove completion. |

A future completed status requires documented finality or authorized dated confirmation linked to the tournament. Ongoing requires positive progression evidence, cancellation an explicit verified marker, and registration state a verified registration signal. Actual timestamps must have distinct verified meanings. H1 remains unknown and unfiltered during extraction.

## Preliminary KPI availability

These references are staged in the [canonical catalog](../business/kpi_catalog.md). They identify candidates for future validation, without calculating business KPIs here.

| Domain | Canonical P0 candidates | Evidence and constraints |
| --- | --- | --- |
| Volume, participation and segmentation | B1-001, B1-002, B3-001, B3-002, B3-004 | Source tournament, reported count, format and event mode populated. Greater historical coverage, comparable windows and finality policy required. |
| Archetypes and performance | B4-002, B4-004, B4-007, B5-002 | Archetype IDs on 454/479 and valid rank on 455/479. Scope IDs, quantify missingness, confirm completion and eligible field denominators. |
| Deck coverage and construction | C8-001, C1-001, C1-002, C1-008 | Deck presence and count fields support profiling. Validate ranked eligibility and identity grain. Online-only decklists constrain applicability. |
| Source set adoption | C2-001, C2-002 | Set codes present on 11,325/11,325 observed card entries. Source-only usage is possible with coverage disclosures. Confirm cross-source mappings for canonical adoption. |

Card catalog enrichment needs independently authorized printing-to-gameplay mappings and format history. Price enrichment requires verified product identity, quotes, currency, condition and as-of policy. Player-level participation analyses additionally require privacy approval and identity stability. No 148-metric registry was implemented. [Data quality](../data_sources/limitless_data_quality.md) · [MongoDB proposal](mongodb_collection_schema_proposal.md)

