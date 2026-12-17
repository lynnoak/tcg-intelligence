# Phase 2.1.2 · Development default

The [interactive CLI](README.md) selects the installed Qwen3.5 4B with thinking disabled and V3. It checks the existing catalog digest and retains Qwen2.5 7B and V2 options. One sequential request uses temperature 0, seed 42, context 4096 and at most 512 generated tokens. Historical settings below remain frozen.

# Local models · Phase 2.1.1

The [versioned model registry](../../configs/llm/models.json) records full digests, roles, licensing, advertised capabilities and requested settings. All three local tags reported Q4_K_M and Apache License 2.0 on December 15, 2026. Preserve applicable license and notice obligations when distributing weights.

| Configuration | Model | Local capabilities | Thinking | Runtime |
|---|---|---|---|---|
| A1 / A2 | qwen2.5:7b | Text and tools | Omitted | Qwen2 Go template with XML tool calls |
| B1 / B2 | qwen3.5:4b | Text, vision, tools and thinking | Explicit false | Qwen3.5 renderer and parser, default thinking enabled |
| C1 / C2 | ministral-3:3b | Text, vision and tools | Omitted | Ministral parser with TOOL_CALLS syntax |

The frozen registry retains the original 7B default and pre-study status. See the [completed comparison](model_evaluation.md) for measured results. All three models passed the native integer call and independent schema-constrained output probes. With all five tools visible, ChatOllama sent think=false for all 18 scored B requests and omitted it for all 34 scored A and C requests. B2 is recommended for supervised request generation. A2 completed more questions but accepted a wrong observation window.

Ollama 0.40.22, ollama 0.6.5, langchain-ollama 1.2.0, langchain-core 1.9.5, Pydantic 2.14.4. The runner compares digests before inference and records sent options at the local HTTP boundary. Server-level behavior beyond reported metadata cannot be inferred. No additional downloads, provider or dependency required.
