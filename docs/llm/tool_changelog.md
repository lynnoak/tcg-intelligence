# Tool interface compatibility

| Interface | Responsibility | Regression evidence |
| --- | --- | --- |
| Registry | Allowlisted definitions and typed arguments | [Schema snapshot](../../configs/llm/tool_schemas.json) |
| V2 | Validated analytical calls and evidence | [Execution schemas](../../configs/llm/analytics_schemas.json) |
| V3 | Simplified requests normalized to V2 | [Input schemas](../../configs/llm/v3_schemas.json) |
| V4 | Resolve identities and constrain selection before execution | [Entity cases](../../configs/llm/entity_cases.json) |

Preserve older interfaces for reproducible comparisons. [Tool contracts](tool_contracts.md) document validation and [evaluation](model_evaluation.md) separates deterministic checks from live results.
