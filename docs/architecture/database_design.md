# MongoDB operational storage design

MongoDB is the primary operational store for normalized business entities. The document model accommodates source differences and changing nested structures. BSON validators, collection indexes and application checks enforce business invariants. A relational warehouse remains useful for analytical joins and ad hoc SQL.

| Layer | Responsibility |
| --- | --- |
| Raw JSON and manifests | Authoritative acquisition evidence, source lineage, response hashes, and offline replay. MongoDB observations reference this evidence. |
| MongoDB | Shared operational database for Dataset B tournament observations and Dataset C deck and source-printing observations. Market data remains planned. |
| Parquet | Future portable, versioned analytical interchange and export. |
| DuckDB | Optional future SQL engine for analytical marts, reproducible queries, and ML preparation. Existing dependencies are retained. |

Use the synchronous PyMongo client with a configurable URI and database name. Local Docker and a future Atlas deployment share the same connection implementation. A client is opened explicitly, reused for that operation, and closed on exit. Connection configuration, target verification, and diagnostics live in the storage package. Source adapters, normalization, profiling and business rules remain independent.

The loader accepts verified normalized artifacts and an injected MongoDB database at the storage boundary. Immutable observations retain group lineage, and two mutable projections expose current tournament and printing information. The analytical layer is deferred. [Collection contracts](mongodb_collection_contracts.md) · [Indexes](mongodb_index_design.md) · [Ingestion](ingestion_design.md)

Phase 0.2.2b.3.0 creates `project_metadata` and `_connection_test` in the local database through guarded scripts. Future public demos should use explicitly synthetic fixtures. Public source access does not grant redistribution rights. Keep raw responses, player records, credentials, dumps and private exports out of Git.

[Deployment and verification](database_deployment.md) · [Conceptual model](conceptual_data_model.md)
