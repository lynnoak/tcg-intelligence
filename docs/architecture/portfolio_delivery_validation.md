# Portfolio delivery validation

**SYNTHETIC DATA READY FOR DASHBOARD — REAL STORAGE BLOCKED**

The frozen real plan covers 7 September through 6 December 2026 UTC, end exclusive 7 December. Authorized dry-run and apply both return exit 3. No real API requests were made, no candidate events were discovered or inspected, and no new real archive was created. Therefore real weekly coverage, accepted and quarantined counts, matching coverage, publication, replay, and database storage are unmeasured. There is no real cohort to inspect in Compass. The active storage decision is `limitless_retention_block()` in the [retention module](../../src/tcg_intelligence/storage/retention.py). The missing decision is approval, grounded in applicable source-use evidence, for private persistent storage of the minimized archive and normalized Portfolio v1 records in local MongoDB. Document its scope and retention conditions and update the controlled gate only after approval. Public aggregate release, raw redistribution and commercial deployment require separate assessment. No permission request was sent. [Source conditions](../data_sources/card_adoption_sources.md)

## Read-only validation

The H1 reader reverified the exact raw and normalized archive, typed entities, references and logical batch ID. All 100 checked raw and interim H1 files retained their hashes. Counts remained 10 tournaments, 479 standings, 446 decks, 11,325 entries and 525 source printings. Independent in-memory calculations covered all six KPIs on the online Standard subset. Seven events had 446 eligible decks and 26,760 attributed copies across 22 observed sets and 525 printing keys. H1 remains a full-standing correctness archive. Its scope and dates differ from Portfolio v1.

The guarded MongoDB server reported version 8.0.34 and compatible validators and indexes in both databases. The main database and five existing synthetic databases retained identical document, collection and index fingerprints across the read-only check. The project and unrelated Docker container identities, states, start times, mounts and networks matched. The existing published synthetic portfolio archive passed all 11 reference categories. The stored run shows three attempts with a succeeded final replay, 77 matched business documents, no inserted or modified business documents, and two published groups. This audit used retained replay evidence and did not update attempts. The original controlled interruption had zero visible groups.

### Collection inventory

Sizes are bytes from read-only MongoDB statistics. The main database contains two local infrastructure records. The synthetic database contains the published fixture and its ownership record. `_id_` is present on every collection listed. Index names below are in addition to `_id_`.

| Collection and purpose | Representative fields | Main count / logical / allocated / indexes | Synthetic count / logical / allocated / indexes | Other indexes |
| --- | --- | ---: | ---: | --- |
| `tournaments` current event context | `source_tournament_id`, `format_id`, `scheduled_start_at` | 0 / 0 / 4,096 / 12,288 | 2 / 2,478 / 20,480 / 61,440 | `source_tournament`, `game_format_schedule` |
| `standings` retained cohort rows | `observation_group_id`, `decklist_state` | 0 / 0 / 4,096 / 12,288 | 65 / 73,834 / 32,768 / 65,536 | `group_placement`, `group_archetype` |
| `decks` normalized deck validity | `standing_id`, `structural_status`, `size_status` | 0 / 0 / 4,096 / 12,288 | 2 / 3,294 / 20,480 / 61,440 | `standing_deck`, `group_decks` |
| `deck_cards` ordered card entries | `deck_id`, `set_code`, `collector_number`, `quantity` | 0 / 0 / 4,096 / 16,384 | 5 / 7,162 / 20,480 / 81,920 | `deck_category_ordinal`, `printing_batch`, `group_set` |
| `source_card_printings` recorded printings | `provider`, `game`, `set_code`, `collector_number` | 0 / 0 / 4,096 / 8,192 | 3 / 3,280 / 20,480 / 40,960 | `source_printing` |
| `tournament_observations` coherent event snapshots | `ingestion_batch_id`, `observed_at`, `verification_status` | 0 / 0 / 4,096 / 16,384 | 2 / 5,974 / 20,480 / 81,920 | `tournament_observation_order`, `observations_by_batch`, `observations_by_acquisition` |
| `ingestion_runs` publication and replay state | `status`, `attempt_count`, `matched_counts` | 0 / 0 / 4,096 / 12,288 | 1 / 2,448 / 20,480 / 61,440 | `ingestion_by_acquisition`, `ingestion_by_status` |
| `project_metadata` ownership | `project_name` | 1 / 126 / 20,480 / 20,480 | 1 / 104 / 20,480 / 20,480 | |
| `_connection_test` bootstrap marker | `_id` | 1 / 192 / 20,480 / 20,480 | Absent | |

Main total was 318 logical bytes and 200,704 allocated bytes including indexes. Synthetic total was 98,574 logical bytes and 651,264 allocated bytes including indexes. The final verified synthetic archive measured 9,542 bytes. The budgets of 300 MiB for MongoDB and 1 GiB for artifacts cannot yet be assessed on real Portfolio v1 data.

### Dashboard data contract and result examples

The synthetic portfolio uses the named acquisition `20260105T000000Z-abcd0064`. Its mock acquisition used six in-memory requests. Both sampled events were inspected and retained. The observed week begins 29 December 2025 UTC. It had 75 observed standings, 10 placement exclusions, 65 qualifying standings, three supplied lists, two eligible decks, five card documents, three printings and two source sets. Decklist supply was 3/65 and eligibility was 2/65. All other weeks in the synthetic manifest have empty selected cohorts. Real catalog enrichment was skipped because no real portfolio printings were acquired. Historical H1 catalog evidence covers 205 inspected keys in five sets, with 112 exact and 93 verified-padding matches. [Prior matching validation](focused_card_acquisition.md)

The independent Python calculation reproduced every card and set ranking returned by MongoDB and the observed weekly and monthly result rows. Empty periods returned null values. Only three synthetic printings and two sets exist, so top-20 results contain fewer rows.

| Metric | Representative synthetic result for TEST / 001 or TEST set |
| --- | --- |
| C1-001 | 1 / 2 = 0.5 |
| C1-002 | 6 copies |
| C1-003 | 6 / 1 = 6 copies per including deck |
| C2-002 | 1 / 2 = 0.5 |
| C2-001 | 10 / 120 |
| ADOPT-02 | 10 / 10 = 1.0 |

The other synthetic set, OTHER, ranked first with inclusion 2/2 on printing 010, 110 copies, a mean of 55, set penetration 2/2, usage share 110/120 and concentration 110/110.

```json
{"metric_id":"C1-001","set_code":"TEST","collector_number":"001","numerator":1,"denominator":2,"value":0.5,"status":"available","unit":"proportion"}
```

The enclosing report includes filters, period bounds, selected observation evidence, completion counts and coverage. Keep the denominator for the whole eligible cohort when filtering display rows. The [six metric definitions](card_adoption_bootstrap.md) and [query CLI](../../scripts/query_card_adoption.py) are the Dashboard-facing contract. These results concern observed adoption among sampled Top-64 standings and cannot establish purchases, inventory demand, or global market share.

```powershell
$fixture = @('--synthetic-database','tcg_intelligence_ingestion_test_8c25b4ec',
             '--portfolio-evidence','data/processed/portfolio/final-verified-0064',
             '--start','2025-10-06','--end','2026-01-05','--top','20')
uv run --offline python scripts/query_card_adoption.py @fixture --metric C1-001
uv run --offline python scripts/query_card_adoption.py @fixture --metric C1-002
uv run --offline python scripts/query_card_adoption.py @fixture --metric C1-003
uv run --offline python scripts/query_card_adoption.py @fixture --metric C2-002 --period week --set-code TEST
uv run --offline python scripts/query_card_adoption.py @fixture --metric C2-001
uv run --offline python scripts/query_card_adoption.py @fixture --metric ADOPT-02
uv run --offline python scripts/query_card_adoption.py @fixture --metric C1-001 --period week --set-code TEST --collector-number 001
```

The four remaining metrics were assessed and left unimplemented. **C1-009** needs comparable inclusion periods and a nonzero prior inclusion for relative growth. **ADOPT-01** needs comparable periods for a percentage-point change in set penetration. **C2-005** needs a verified complete eligible printing inventory and evidence of historical legality. **C2-006** needs a defensible release anchor and comparable release-relative periods. A single observed synthetic week and disconnected H1 evidence do not supply those prerequisites.

### MongoDB Compass

Connect to `mongodb://127.0.0.1:27018/`. Open `tcg_intelligence_ingestion_test_8c25b4ec` for current portfolio examples. After authorized ingestion, open `tcg_intelligence` and follow the same steps using the real acquisition and batch IDs. The main database currently has no published business rows.

1. Open `ingestion_runs` and filter `{"status":"succeeded","_id":{"$regex":"^portfolio-ingestion:"}}`. Copy the batch `_id`. Legacy archive batch IDs begin with `ingestion:`. Use the explicit acquisition ID to distinguish real and synthetic execution evidence.
2. Open `tournament_observations` and filter `{"ingestion_batch_id":"<batch-id>","verification_status":"verified"}`. Inspect the embedded `tournament` and its completion status. Copy its observation `_id`.
3. Filter `decks` by `{"observation_group_id":"<group-id>","structural_status":"valid","size_status":"expected"}`. Copy a deck `_id`. In `deck_cards`, filter `{"deck_id":"<deck-id>","set_code":"TEST","collector_number":"001"}`. Use the string collector number with its leading zeros.
4. To inspect the recorded printing, open `source_card_printings` and filter `{"game":"PTCG","set_code":"TEST","collector_number":"001"}`. Current printing documents are operational projections. Group-scoped deck entries are the observation facts.
5. For a set breakdown in a selected verified observation, run the following in the `deck_cards` Aggregations tab. This inspection shows copy totals and distinct including decks for that group. Use the query interface for full cohort denominators and one-group-per-event selection.

```javascript
[
  { $match: { ingestion_batch_id: "<batch-id>", observation_group_id: "<group-id>" } },
  { $match: { set_code: { $type: "string", $ne: "" }, quantity: { $gt: 0 } } },
  { $group: { _id: "$set_code", copies: { $sum: "$quantity" }, decks: { $addToSet: "$deck_id" } } },
  { $project: { copies: 1, including_decks: { $size: "$decks" } } },
  { $sort: { copies: -1, _id: 1 } }
]
```

Dashboard development can proceed on this synthetic cohort. [Gated real execution commands](portfolio_dataset_v1.md#commands-and-gates)
