# Offline Limitless normalization design

Phase 0.2.2b.3.2 implements normalization and domain validation using the verified H1 acquisition. The adapter verifies the manifest, routing, file inventory and response hashes. The mapper interprets the source-specific fields, the strict Pydantic models define provider-independent entities, and the Pokémon module checks supported deck structure and size applicability. The workflow validates references and publishes local evidence artifacts. Generic profiling, MongoDB and the KPI catalog are independent. [Normalized entity contracts](normalized_entity_contracts.md) · [Source mapping](../data_sources/limitless_normalization_mapping.md)

## Identity, history and replay

IDs have a kind and version prefix followed by SHA-256 of a canonical typed JSON tuple with identity version and components. Numeric values and strings have different encodings. Tournament keys scope the source tournament ID by provider and game. Source-printing keys additionally use the exact set code and collector number. Neither proves cross-provider identity.

An observation group has a stable ID from the tournament business ID and the existing snapshot-local IDs of its detail object, standings response root and listing row. Each snapshot-local ID incorporates provider, acquisition run, relative path, response hash and JSON Pointer. The execution manifest holds all three evidence references for the group. Replays of the same acquisition keep the group ID. A new acquisition produces a different group, even when the response bytes are equal. A standing ID uses the snapshot-local standing ID. A deck uses the standing ID plus the exact deck-node snapshot ID. A card entry uses its deck ID and concrete pointer, including category and source ordinal.

Immutable raw evidence supports reprocessing and troubleshooting. No lasting player identity is asserted. Do not equate omission from a later snapshot with deletion. Later loading should insert snapshot observations idempotently and upsert current tournaments by their stable business key. Promote a coherent observation group only under an approved selection policy. Analytical views must choose one appropriate group per tournament to avoid double counting.

## Dispositions and privacy

- **Accepted** means the observation meets the storage contract. Informational issues can still qualify its use.
- **Accepted with warnings** retains usable evidence with a mapping or domain limitation.
- **Quarantined** retains a typed observation and pointer locally. A loader must exclude it from ordinary business writes pending review. Invalid deck structures quarantine derived card rows too. A structurally usable deck can contain quarantined entries and remains explicitly incomplete.
- **Rejected** prevents publication of the batch when identity or reference integrity fails. A verified identity or reference failure records structured issues and a rejection manifest, with zero business documents. An unverified raw archive fails before normalization.

Each issue records code, severity, entity, observation ID, relative source path, lineage, explanation, stage and disposition. Conflict issues also retain the second evidence reference. Raw source values are omitted from issue messages. The normalized entities omit all player IDs, display names and player countries. Longitudinal player matching requires separately verified permissions, retention controls, and an identity policy. Local artifacts remain private, including tournament titles and card labels. Source access and redistribution remain distinct.

Storage eligibility follows disposition. Observed-data analytics additionally require an explicitly eligible cohort and field coverage. Verified-completed-event analytics require affirmative finality evidence. H1 has no verified completed events. Placements remain observed ranks and unknown completion does not exclude records from normalized storage.

## Execution

```powershell
uv run --offline python scripts/normalize_limitless_data.py --run-id 20261210T142049Z-f8e714e7
```

Each execution creates a new ignored directory under `data/interim/limitless/<acquisition>/normalized/<execution>/`. The workflow hashes and verifies the five entity JSONL files, issues JSONL and summary, then re-verifies raw evidence before publishing a complete manifest. Per-collection stable hashes omit only `processing.processed_at`. Each manifest also records versions, execution timestamps, input and output hashes and the observation groups. Artifacts without a complete manifest are unsuitable for loading.

H1 reconciled to 12,785 accepted entities, including 10 tournaments, 479 standings, 446 decks, 11,325 entries and 525 source-printing tuples. The 10 informational issues concern completion. There were zero warning, error, critical, quarantined or rejected records in H1. Two executions produced equivalent record content, IDs and observation groups. All 22 original response hashes, the original manifest hash and seven artifact hashes per execution matched. BSON encoding was exercised for all records offline.

H2 remains a pilot of up to 300 accessible entries. H3 remains conditional historical coverage across multiple release cycles. The current reader covers the existing single-page verified archive layout. Bulk loaders, external evidence, new source capabilities, complete legality rules and formal KPI eligibility remain future work.

