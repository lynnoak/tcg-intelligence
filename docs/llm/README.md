# AI Analyst

Choose Data Analysis for calculations and Knowledge Assistant for documentation. Both require the synthetic policy. The user selects the mode explicitly.

## From question to evidence

1. Resolve expansion and card identities against the verified cohort. Preserve collector strings. Ask for clarification when a singular match is ambiguous. A ranking and a request for all versions have different scopes.
2. Build a bounded plan. Require explicit confirmation where applicable and refuse selections above five. Keep each printing's evidence separate and report partial failures.
3. Validate the proposed fields against the independently resolved identity, metric and period. V4 supports entity-aware requests, V3 simplifies input and V2 provides the validated execution contract. Reject conflicts. Allow at most one repair of a rejected request.
4. Execute approved read-only tools. Render measurements and references in Python. Optional interpretation cannot replace the verified result.

See [tool contracts](tool_contracts.md), [catalog](tool_catalog.md), [model identities](model_catalog.md) and [evaluation results](model_evaluation.md).

## Reproduce an analytical question

Complete the [dashboard setup](../dashboard.md) first. Use local Ollama with the catalogued qwen3.5:4b model and the verified fiction-2 cohort.

~~~powershell
uv run --offline python scripts/ask_analytics.py --question "Show the weekly penetration rate of F07 for all five weeks starting in March 2026."
~~~

The CLI supports controlled interface comparisons. The [study protocol](../../configs/llm/ablation_protocol.json) and [cases](../../configs/llm/ablation_cases.json) document experimental inputs. Model traces stay local. Run offline contract tests without a live model using uv run --offline pytest tests/test_llm_contracts.py tests/test_entities.py.

## Document questions

[Retrieval](rag.md) searches selected paragraphs from five approved documents. The answer path validates supplied citation IDs and supports abstention. It cannot execute analytical tools. Check the original passages for factual support.
