# Ingestion and publication design

Select explicit acquisition and normalization execution IDs. The reader checks the supported schema versions, archive paths and inventory, manifest and artifact hashes, bytes and counts, strict typed JSONL and dispositions. It verifies raw evidence through the offline snapshot reader and independently regenerates normalized evidence to reconcile groups, identities, immutable fields, lineage and issues. Invalid or quarantined inputs fail before database writes.

The logical batch ID hashes deterministic canonical evidence including provider, acquisition ID, normalization/entity/storage versions and normalized logical digests. Execution IDs, processing timestamps and compression or file timing are outside the identity. Up to five recent attempt records retain exact execution and manifest/artifact hashes. A replay with equivalent content uses the same keys across all seven collections.

The loader verifies the local Compose target and metadata. One database-wide loader lock serializes writers. The batch moves through `loading`, `validating` and `succeeded`, with failures recorded as `failed`. Ordered, acknowledged upserts use stable `_id` and insert-only writes for observations, in chunks of at most 500. Conflicting immutable content fails validation. Read-back checks exact identifiers and BSON content plus counts, group coherence and 11 reference categories before advancing the group verification markers and publishing the batch.

An observation is selectable when its group is verified and its batch is succeeded. The publication authority is the batch document. The standalone server allows staged writes to exist physically before publication. Select one latest verified group per tournament by observation time or pass an acquisition, group or as-of filter. An ambiguous timestamp tie raises an error. Observed data may have unknown completion. Current tournament and printing projections reconcile after publication and can lag. Analytical queries use selected group snapshots and child observations, including during projection recovery. Printing identity remains source-scoped and the bounded current summary tracks label conflicts across published observations.

On a recoverable partial failure, rerun the same verified batch. The loader inserts missing documents, checks existing content and repeats read-back before publication. A replay of a succeeded batch can repair pending projections. A process kill can leave a stale lock and a loading or validating batch. Confirm the original loader has stopped and verify the lock owner and target before clearing only that lock, then replay the same artifacts. Business observations remain for diagnosis. No automatic eviction, cross-collection transaction, production migration, or historical-scale performance guarantee is provided in this phase.

```powershell
uv run --offline python scripts/initialize_business_schema.py
uv run --offline python scripts/load_normalized_data.py --run-id <acquisition-id> --normalization-id <execution-id> --dry-run
uv run --offline python scripts/verify_database.py
uv run --offline python scripts/validate_synthetic_ingestion.py --apply
```

Pass both explicit IDs to `verify_database.py` for published batch verification. The real Limitless `--apply` command fails closed pending approval for database retention. The synthetic CLI generates fixtures locally and writes to a fresh isolated database. Public access and bounded inspection leave database retention and redistribution unresolved. Raw evidence, derived datasets, player-level records, exports, credentials and actual environment files stay out of Git and review bundles. Future Atlas requires separate authorization, target and operational validation. [Deployment](database_deployment.md) · [Validation](database_validation.md)
