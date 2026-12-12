# MongoDB validation — Phase 0.2.2b.3.3

On 11 December 2026 the storage guard verified the healthy Compose `mongodb` service in `tcg-mongodb`, the named volume `tcg_mongodb_data`, loopback endpoint `127.0.0.1:27018`, Compose ownership and MongoDB process identity. MongoDB 8.0.34 and PyMongo 4.20.3 were used. The two unrelated MongoDB containers had identical container IDs, start times, state, volume mounts and networks before and after the final run. The project schema initialized twice. The second pass created zero collections and indexes.

| Collection | Main expected | Main actual | Synthetic expected | Synthetic actual |
| --- | ---: | ---: | ---: | ---: |
| tournaments | 0 | 0 | 1 | 1 |
| standings | 0 | 0 | 4 | 4 |
| decks | 0 | 0 | 3 | 3 |
| deck_cards | 0 | 0 | 3 | 3 |
| source_card_printings | 0 | 0 | 1 | 1 |
| tournament_observations | 0 | 0 | 2 | 2 |
| ingestion_runs | 0 | 0 | 2 | 2 |
| project_metadata | 1 | 1 | 1 | 1 |
| _connection_test | 1 | 1 | 0 | 0 |

Synthetic results are from `tcg_intelligence_ingestion_test_2dd183d2`. MongoDB verified seven validators and 15 application indexes on initialization and replay, and rejected boolean quantity, numeric collector number and a timestamp string with validation error 121. The valid synthetic read-back compared encoded BSON content at database precision, exact identifiers, group counts and current projection contents. All 11 reference checks passed for both batches with zero missing references, orphans, cross-observation mismatches or unexpected fanout.

| Synthetic operation | Inserted | Matched | Bulk modified | Projection modified |
| --- | ---: | ---: | ---: | ---: |
| Recovery after interruption before card writes | 2 | 7 | 0 | 2 |
| Exact replay | 0 | 9 | 0 | 0 |
| Equivalent normalization replay | 0 | 9 | 0 | 0 |
| Older batch arriving late | 5 | 2 | 0 | 1 |

Totals cover five business collections and the observation group. Attempt metadata is updated separately. The interrupted attempt staged two standings and exposed zero groups. Exact and equivalent replays preserved content and creation timestamps. A late older observation left the newer group selected by default and was available through explicit historical selection. The single printing accumulated three published entries and two distinct labels with conflict status.

The published synthetic cohort covered one online tournament, two standings, two available decks out of two, two decks with quantity 60, two card entries and one source printing. Set `TEST` contributed quantity 120 and the fixture archetype appeared in both standings. The unhinted top-placement plan used `group_placement` and examined one key and one document. The unhinted group/set lookup used `group_set` and examined two keys and two documents. Both included IXSCAN and FETCH. These results validate query behavior on a tiny synthetic corpus.

Two equivalent H1 executions produced the same logical batch ID and plan with zero database writes. The offline checks reconciled 10 groups, 10 tournaments, 479 standings, 446 decks, 11,325 entries and 525 source printings, with zero exclusions. The real apply command returned exit 1 at the retention gate. Main database counts matched before and after testing. H1 database loading, BSON read-back and query results remain pending retention permission.

Run `uv run --offline pytest -v` for the offline suite (165 passed on this run). Manual Compass inspection for this phase remains pending. In Compass open `mongodb://127.0.0.1:27018/`, select the main database to inspect the seven collections and their Indexes and Validation tabs, then open the synthetic database above. Filter `ingestion_runs` with `{"status":"succeeded"}`, open the corresponding verified group by `ingestion_batch_id`, and query standings, decks and card entries by that group's `observation_group_id`. Inspect the BSON date and integer types in the group and deck-card documents. The synthetic database is intended for inspection and persists on the local volume.
