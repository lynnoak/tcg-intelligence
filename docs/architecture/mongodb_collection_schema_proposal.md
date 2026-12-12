# Proposed MongoDB collection schemas

The [normalized entity and loading contracts](normalized_entity_contracts.md) supersede field names and requiredness in this early proposal where they differ. The validated JSONL remains local. No collection schema has been applied.

This is a proposal for a shared MongoDB database with logical Dataset B and C domains. No validators, indexes, collections or business data were applied in this phase. Counts below describe H1 evidence, not stored records.

| Collection | Domain and grain | H1 support | Candidate identity | Unresolved fields |
| --- | --- | ---: | --- | --- |
| `tournaments` | B, current source tournament | 10 | Provider + game + source tournament ID | Completion evidence, venue, historical revisions |
| `standings` | B, one source standing observation in one tournament snapshot | 479 | Snapshot record ID. Tournament + restricted player ID is a reconciliation candidate. | Stable cross-run identity, finality, permitted retention |
| `decks` | C, one observed deck node or verified slot per standing snapshot | 446 | Snapshot record ID, standing reference and provisional node slot | Source version, multi-deck rules, eligibility |
| `deck_cards` | C, one entry per deck/category/source ordinal | 11,325 | Deck observation ID + category + ordinal | Canonical identity and legality |
| `source_card_printings` | C, one observed provider/game/set/collector-number tuple | 525 | Exact namespace tuple | Stable cross-source mapping, reprints and marketplace identity |

```mermaid
erDiagram
    TOURNAMENTS ||--o{ STANDINGS : has_observations
    STANDINGS ||--o{ DECKS : has_deck_observations
    DECKS ||--o{ DECK_CARDS : contains_entries
    SOURCE_CARD_PRINTINGS o|--o{ DECK_CARDS : provisionally_identifies
```

## Document conventions

Use deterministic string `_id` values built from validated, versioned namespace components. Length-delimited encodings or a hash of canonical tuples avoid delimiter ambiguity. Store source components separately for inspection. MongoDB ObjectIds are suitable for database-generated identity but do not by themselves support acquisition idempotency. Provider keys require independent stability evidence before they can identify mutable business records.

All documents require `schema_version` (BSON int), `created_at` and `updated_at` (BSON datetime), and source lineage or observed evidence references. Lineage embeds provider, run ID and game, relative snapshot path, response SHA-256, endpoint, exact pointer, and acquired-at UTC datetime. For a current tournament or printing projection store relevant observation references separately if they grow unbounded. Preserve original scheduled text and source types in raw evidence. Use absent for unobserved values, BSON null for explicit source null where contractually meaningful, and a distinct unknown evidence state for unresolved semantics. Never fill gaps with synthetic zeroes or prices. Timestamps record distinct source, acquisition and processing times.

| Collection | Required document fields and BSON types | Optional/embedded fields and mappings | Candidate validators and indexes |
| --- | --- | --- | --- |
| `tournaments` | String `_id`, `provider`, `game`, `source_tournament_id`. Required lineage and metadata. | `name`, format and platform strings. `date` → `scheduled_start_at` datetime. `players` → nonnegative reported count int. Embed organizer, visibility and phase configuration. Mode from `isOnline`. Completion status defaults to unknown with optional separately verified time and evidence. | Validate namespace and nonnegative counts, UTC BSON dates, explicit status enum. Candidate unique compound provider/game/source ID. Query index game/format/scheduled start and status. |
| `standings` | String snapshot `_id`, `tournament_id`, lineage and metadata. | Nullable `placement` from `placing`, embedded integer wins/losses/ties from `record`, optional drop and embedded `deck.id/name` archetype. Restricted source `player` ID where permitted. Omit display name by default and treat country as separately governed. | Validate positive ranks when non-null and counter ranges once semantics are verified. Unique observation ID. Candidate query index tournament/acquisition/rank and a restricted tournament/player lookup after review. |
| `decks` | String snapshot `_id`, `standing_id`, `tournament_id`, lineage, metadata, deck state string. | Present deck node reference, format, nullable total quantity, optional source slot when verified. Observed deck state remains separate from legal status. | Validate state enum and nonnegative size when present. Candidate unique standing snapshot/node slot once slot semantics are known. Query index tournament/acquisition. |
| `deck_cards` | String `_id`, `deck_id`, category string, nonnegative ordinal int, lineage and metadata. | Source name, set code and collector number strings when usable, quantity int when valid, optional `source_printing_id`. Retain invalid or incomplete observation evidence by pointer without coercion. | Candidate unique deck/category/ordinal. Validate ordinal and positive mapped quantities. Query index source printing/deck. |
| `source_card_printings` | String `_id`, `provider`, `game`, `source_set_code`, `source_collector_number`, lineage and metadata. | Optional observed label and dated evidence. Gameplay equivalence and canonical printing IDs remain unresolved. | Candidate unique provider/game/set/number using exact string semantics. Query index provider/game/set. |

References connect independently queried entities. Keep deck cards as individual documents to support cross-deck printing queries and targeted indexes. Deck documents embed bounded summary metrics and category counts only. Avoid a second authoritative card array that would need synchronization. Embed organizer, format, and archetype attributes at observed grain initially. Defer standalone organizer and archetype collections until stable identities and update needs are visible. Defer players pending permission and longitudinal identity review. Canonical gameplay cards, card printings, sets, market products and prices remain distinct future collections that need authorized source data.

## Multi-run update semantics

- Keep raw snapshots immutable. Record each response's acquired-at time and any independently verified source-effective timestamp. Preserve differences as new observations, including revised metadata, participant counts, standings and newly available or changed lists.
- Derive snapshot observation identities from the declared run and source locator. Replaying a run uses the same identities and insert-if-absent semantics. Content hashes can detect unchanged evidence but cannot prove equivalence across tournaments or providers.
- Upsert current tournaments by provider/game/source ID. Advance a current pointer only when selection policy accepts the newer evidence. If conflicting or out-of-order observations arrive, retain both, flag ambiguity, and keep the last accepted current state. Creation timestamps remain stable. Updates record transformation and schema version.
- Treat standings and decks as snapshots until stable standing and deck-slot identities are established. Select one eligible observation set per tournament and as-of policy for analysis to prevent replay doubling. Later missing records do not imply deletions. No automated synchronization or deletion is proposed.
- Keep source printing keys scoped. Treat canonical card mappings and prices as separate versioned relations, with provider-specific provenance, language/variant handling and price-effective dates.

Any future storage of source player identifiers requires verified permission, access controls, retention limits, and documented minimization. Pseudonymization can support controlled joins but does not anonymize the source. Lot size, unique constraints, and deletion policies require validation beyond H1 before deployment. [Observed contract](limitless_data_contract.md)

