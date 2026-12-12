# MongoDB collection contracts

Phase 0.2.2b.3.3 implements five business collections and two operational collections in the dedicated local database. The preceding [normalized interchange contract](normalized_entity_contracts.md) governs the JSONL. The `project_metadata` and `_connection_test` infrastructure collections retain their existing contract.

| Collection | Grain and identity | Lifecycle |
| --- | --- | --- |
| `tournaments` | One deterministic provider/game/source-event ID | Current projection from the latest published observation |
| `standings` | One deterministic standing ID at a position in an acquisition-scoped group | Immutable after insertion |
| `decks` | One deterministic deck ID for an observed standing with a usable list | Immutable after insertion |
| `deck_cards` | One deterministic entry ID per deck, category and ordinal | Immutable after insertion |
| `source_card_printings` | One deterministic provider/game/set/collector-number identity | Stable source identity with bounded published-name statistics |
| `tournament_observations` | One deterministic tournament and acquisition observation group | Immutable snapshot with a forward-only verification marker |
| `ingestion_runs` | One deterministic logical batch ID, plus a transient loader lock | Mutable attempt and publication metadata |

A group embeds the normalized tournament snapshot, provider and game, parent and batch IDs, acquisition ID, observed time, expected standing/deck/card counts, completion and verification states, and listing/detail/standing evidence. Child observations carry the same group ID and batch ID. Keep cohort joins within one group per tournament.

```mermaid
erDiagram
    INGESTION_RUNS ||--o{ TOURNAMENT_OBSERVATIONS : publishes
    TOURNAMENTS ||--o{ TOURNAMENT_OBSERVATIONS : observed_as
    TOURNAMENT_OBSERVATIONS ||--o{ STANDINGS : contains
    TOURNAMENT_OBSERVATIONS ||--o{ DECKS : contains
    TOURNAMENT_OBSERVATIONS ||--o{ DECK_CARDS : contains
    STANDINGS ||--o| DECKS : records
    DECKS ||--o{ DECK_CARDS : contains
    SOURCE_CARD_PRINTINGS ||--o{ DECK_CARDS : identifies
```

MongoDB applies strict `$jsonSchema` validation with action `error`. The loader maps supported Pydantic schema constraints to BSON and checks initialized definitions before writes. Timestamps on stored entities and observations use native UTC BSON dates with millisecond precision. String identifiers and collector numbers retain their exact representation. Quantities use BSON integers with positive bounds, booleans use BSON bool, and explicit nullable fields preserve null separately from omission. Nested evidence and modeled objects have declared fields. Business rows carry the storage version and creation/update timestamps. Only accepted dispositions and accepted-with-warnings dispositions are writable. Application validation covers deterministic identity, datetime semantics, lineage, category rules and relationships across collections.

Synthetic excerpts with fields omitted for brevity:

```json
{"_id":"group-example","tournament_id":"event-example","ingestion_batch_id":"batch-example","expected_standings":2,"expected_decks":2,"expected_card_entries":2,"completion_status":"unknown","verification_status":"verified","observed_at":{"$date":"2026-01-02T00:00:00Z"}}
{"_id":"entry-example","deck_id":"deck-example","observation_group_id":"group-example","source_printing_id":"printing-example","set_code":"TEST","collector_number":"001","quantity":60}
{"_id":"batch-example","status":"succeeded","projection_status":"current","attempt_count":3}
```
