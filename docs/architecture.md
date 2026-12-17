# System architecture

Streamlit orchestrates four workspaces. Python owns dataset selection, identity, validation, calculations and evidence. The model can propose a bounded request through typed tools.

| Layer | Responsibility | Contract |
| --- | --- | --- |
| Acquisition | Record source permissions, immutable files and provenance. Generate fictional fixtures independently. | [Source registry](../configs/sources.yaml) |
| Profiling | Discover shapes, distributions, keys and relationships before normalization. | [Output contracts](architecture/profiling_output_contracts.md) |
| Transformation | Preserve upstream identifiers and distinguish absent, invalid and observed data. | [Normalization mapping](data_sources/limitless_normalization_mapping.md) |
| Persistence | Validate the target and business schema, retain replay evidence and guard repeated loads. | [Ingestion](architecture/ingestion_design.md) and [indexes](architecture/mongodb_index_design.md) |
| Analysis | Read verified cohorts using explicit date boundaries and denominators. | [Metric contracts](architecture/metric_contracts.md) |
| Prediction | Build features from prior observations. Read frozen forecast and monitoring artifacts in the UI. | [Forecasting](architecture/forecasting.md) and [monitoring](architecture/anomaly_detection.md) |
| Assistance | Resolve entities and check typed tool requests or retrieve selected paragraphs for document questions. | [AI Analyst](llm/README.md) |

## Trust boundaries

The [public walkthrough](dashboard.md) starts with synthetic generation. Research adapters remain available for separately authorized work under the [data policy](private_research.md). AI Analyst requires synthetic mode. The database, model service and browser stay on loopback.

The KPI registry reads [business Markdown](business/kpi_catalog.md) and metric configuration as structured inputs. The knowledge manifest hashes five selected source files and reconstructs chunks from their paths, headings and line offsets. Treat edits to either group as data-contract changes. See [index validation](llm/rag.md).
