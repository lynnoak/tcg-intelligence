# MongoDB index design

The seven phase collections each have MongoDB's unique `_id_` index. The initializer verifies the following 15 explicit indexes by name, key order and uniqueness. Keys are ascending unless a descending direction is shown.

| Collection | Index | Keys in order | Unique | Purpose |
| --- | --- | --- | --- | --- |
| tournaments | source_tournament | provider, game, source_tournament_id | Yes | Provider identity |
| tournaments | game_format_schedule | game, format_id, scheduled_start_at | No | Format and calendar ranges |
| standings | group_placement | observation_group_id, placement | No | Group placement and top cut |
| standings | group_archetype | observation_group_id, archetype.source_archetype_id | No | Group archetype breakdown |
| decks | standing_deck | standing_id | No | Standing-to-deck lookups |
| decks | group_decks | observation_group_id | No | Group deck coverage |
| deck_cards | deck_category_ordinal | deck_id, category, ordinal | Yes | Preserve distinct ordered entries |
| deck_cards | printing_batch | source_printing_id, ingestion_batch_id | No | Printing history and projections |
| deck_cards | group_set | observation_group_id, set_code | No | Group set queries |
| source_card_printings | source_printing | provider, game, set_code, collector_number | Yes | Provider printing identity |
| tournament_observations | tournament_observation_order | tournament_id, observed_at DESC | No | Latest and historical observation lookup |
| tournament_observations | observations_by_batch | ingestion_batch_id | No | Verification and publication |
| tournament_observations | observations_by_acquisition | acquisition_run_id | No | Explicit acquisition selection |
| ingestion_runs | ingestion_by_acquisition | acquisition_run_id, normalization_version | No | Batch lookup and diagnostics |
| ingestion_runs | ingestion_by_status | status, started_at | No | Publication and recovery queries |

Standing-to-deck cardinality, exact batch membership and cross-observation integrity are checked in application read-back. Existing conflicting definitions stop initialization before it creates anything. The initializer adds missing definitions and reports what it verified. Synthetic unhinted query plans are recorded in [validation](database_validation.md). Performance at historical scale remains unmeasured.
