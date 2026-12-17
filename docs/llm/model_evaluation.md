# Evaluation and limitations

## Supervised release-candidate evaluation

The December 17, 2026 evaluation used the fictional cohort and local model. The [frozen cases](phase_5_1_cases.json) distinguish analytical questions from clarification, refusal and knowledge checks.

| Evidence | Outcome | Interpretation |
| --- | --- | --- |
| Offline regression | 495 passing tests | Deterministic checks and fixtures cover data processing, temporal boundaries, analytical contracts, policy and citations. |
| Live analytics A01-A08 | Five of eight initially correct requests, three successful bounded repairs, eight correct final outcomes | Eleven model calls led to eight tool executions. Zero incorrect analytical results were accepted in this sample. |
| Entity fixtures A09-A10 | Separate comparison evidence and candidate selection | Mocked and deterministic checks in [entity tests](../../tests/test_entities.py). These add no live successes. |
| Preflight A11-A12 | Clarification and rejection | No model or tool needed. |
| Live knowledge review | Five generated answers with valid citation identifiers, two of five fully grounded | Manual review found three acceptable outcomes in six questions including one appropriate abstention. |

Printing identity was incomplete in one answer. Another misstated denominator arithmetic. A forecast explanation conflated baseline selection with separate Ridge criteria despite sufficient evidence. Citation membership checks cannot establish factual correctness. Supervise use and verify claims against excerpts. These observations do not establish production reliability or final V1 acceptance.

## Independent comparison evidence

An earlier supervised reliability run scored 11 of 12 outcomes across six [comparison cases](../../configs/llm/ablation_cases.json) and six [additional cases](../../configs/llm/reliability_cases.json). A weekly series failed safely. This separate run used V3 to V2 with one repair and no interpretation. Do not pool it with the entity-aware evaluation.

For replication, distinguish [input cases](../../configs/llm/analytics_cases.json) from [expected results](../../configs/llm/analytics_expected.json). Preserve the [protocol](../../configs/llm/ablation_protocol.json), [model identities](model_catalog.md), dataset and schema snapshots. Compare full scope and evidence independently of model wording. See [retrieval evaluation](rag.md) for ranking metrics.
