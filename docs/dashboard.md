# Synthetic dashboard walkthrough

Use the repository root and the default synthetic policy. Install Python 3.12, uv and Docker Compose. Start on a fresh machine with unused ports and resources. Compose reserves container tcg-mongodb and volume tcg_mongodb_data. A different project name alone cannot isolate those resources. Never reuse a private research volume for a demo.

## Initialize an empty demonstration environment

~~~powershell
uv sync --locked
docker compose config --quiet
docker compose up -d --wait --wait-timeout 90 mongodb
uv run --offline python scripts/check_database.py
uv run --offline python scripts/initialize_database.py
uv run --offline python scripts/initialize_business_schema.py
uv run --offline python scripts/verify_database.py
~~~

MongoDB listens locally on port 27018. See [deployment and diagnostics](architecture/database_deployment.md). The optional check_mongodb.py smoke test writes a demonstration document.

## Generate the fictional cohort

Run these commands once for a fresh fiction-2 cohort. Generation refuses to overwrite a populated directory. Skip generation and ingestion for an existing verified batch. The ML builds train and evaluate locally. Reuse matching artifacts on subsequent launches.

~~~powershell
uv run --offline python -m tcg_intelligence.pipeline.dashboard_demo --fiction-2 generate
uv run --offline python -m tcg_intelligence.pipeline.dashboard_demo --fiction-2 ingest
uv run --offline python -m tcg_intelligence.pipeline.dashboard_demo --fiction-2 features
uv run --offline python -m tcg_intelligence.ml.build
uv run --offline python -m tcg_intelligence.ml.anomaly_build
uv run --offline streamlit run dashboard.py
~~~

The original fiction-1 walkthrough uses the same generation, ingestion and feature commands without --fiction-2. Predictive Intelligence and AI Analyst use fiction-2.

## Explore a change in adoption

Open http://127.0.0.1:8502. Select fiction-2. In [Set Intelligence](screenshots/Set.png), compare F07 between February 23 and March 2, 2026. Penetration rises while usage share falls. Check eligible decks and attributed copies separately. In [Card Intelligence](screenshots/Card.png), filter to F07 and inspect individual printing contributions. Collector numbers are strings, so preserve leading zeros.

In [Predictive Intelligence](screenshots/Forecast.png), inspect the April 6 forecast, then compare development and holdout errors. Tied growth estimates have no priority ordering. Switch to anomaly monitoring and check coverage before interpreting historical flags.

## Ask supervised questions

Install the [catalogued model](llm/model_catalog.md) in Ollama on 127.0.0.1:11434 and verify its digest and resource requirements. Choose AI Analyst with the synthetic policy. Use fictional questions only.

- [Data Analysis](screenshots/Analyst.png) supports questions such as "How many copies of F07 printing 007 were played during the week of March 2, 2026?" Inspect the resolved scope, date window and evidence. Confirm ambiguous selections before execution.
- [Knowledge Assistant](screenshots/Knowledge.png) requires the [local index build](llm/rag.md). Ask how set penetration differs from usage share. Read the source excerpts and check the arithmetic independently. Valid references can accompany incorrect claims.

Keep services on loopback. The [evaluation](llm/model_evaluation.md) explains the known limitations.
