# TCG Intelligence

**V1 release candidate | Python 3.12 | MongoDB | Streamlit | Local AI**

Which expansions appear in more competitive decks? Which printings explain a change in share? TCG Intelligence connects deck composition to weekly adoption, model evaluation and evidence-backed analysis. Competitive play cannot establish retail demand, inventory needs or sales.

![Synthetic expansion rankings](docs/screenshots/Set.png)

## Explore the dashboard

| Workspace | Try it |
| --- | --- |
| [Set Intelligence](docs/screenshots/Set.png) | Compare the percentage of decks using a set with its share of attributed copies. |
| [Card Intelligence](docs/screenshots/Card.png) | Resolve a printing by expansion and collector number. Check coverage before comparing periods. |
| [Predictive Intelligence](docs/screenshots/Forecast.png) | Compare frozen forecasts with baselines and investigate historical anomaly flags. |
| AI Analyst | [Ask for a calculation](docs/screenshots/Analyst.png) or [inspect cited documentation](docs/screenshots/Knowledge.png). |

## Quick start

Use a fresh checkout, uv, Python 3.12 and Docker Compose. Run from the repository root with the default synthetic policy. The tests run without a live model or research data.

~~~powershell
uv sync --locked
uv run --offline pytest -q
~~~

Follow the [synthetic walkthrough](docs/dashboard.md) to initialize a dedicated MongoDB instance, generate fictional decks and build local forecasts and anomaly assessments. Then run `uv run --offline streamlit run dashboard.py` and open http://127.0.0.1:8502. MongoDB uses loopback port 27018. Local generation uses Ollama on port 11434. [Knowledge setup](docs/llm/rag.md) requires separately cached embeddings model weights and a locally built index.

## How it works

1. **Engineering.** Source adapters, schema profiling, normalization and validation preserve provenance. The synthetic pipeline exercises the [MongoDB contracts](docs/architecture/mongodb_collection_contracts.md) with repeatable ingestion.
2. **Analytics.** [Printing and expansion KPIs](docs/architecture/card_adoption_bootstrap.md) separate eligible decks, distinct inclusion and attributed copies. Signed contributions explain changes in usage share.
3. **Machine learning.** [Walk-forward forecasting](docs/architecture/forecasting.md) compares simple baselines with Ridge regression. [Anomaly detection](docs/architecture/anomaly_detection.md) evaluates median/MAD and Isolation Forest against historical observations.
4. **Local AI.** [Entity resolution and tool calling](docs/llm/README.md) constrain model requests before execution. Python validates scope, permits one bounded repair and renders the evidence. Knowledge questions use a separate five-document retrieval path.

See the [system architecture](docs/architecture.md), [business definitions](docs/business/README.md) and [technical contracts](docs/llm/tool_contracts.md).

## Evidence and limits

The [supervised evaluation](docs/llm/model_evaluation.md) recorded 495 passing offline tests and eight correct final live analytical outcomes, three after repair. Only two of five substantive knowledge answers were fully grounded despite valid citation IDs. Inspect the excerpts before relying on an answer. These small synthetic trials do not establish production reliability.

## Sources and data boundaries

The demonstration uses fictional data. [Limitless Play](https://play.limitlesstcg.com/) informed the tournament integration. [TCGdex](https://tcgdex.dev/) provides a reference for card metadata. See [source attribution and restrictions](docs/data_sources/README.md) and the [research policy](docs/private_research.md). Verify access and redistribution permissions separately. Research datasets, local credentials, execution logs, model weights and generated indexes are excluded.
