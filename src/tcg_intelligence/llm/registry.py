"""Explicit, read-only dispatch. Only validated arguments reach registered implementations."""

from collections.abc import Callable
from dataclasses import dataclass
from types import MappingProxyType

from .benchmark_tools import adoption, growth
from .contracts import Adoption, CardQuery, Change, Contract, Growth, SetQuery


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    purpose: str
    inputs: type[Contract]
    outputs: type[Contract]
    implementation: Callable
    metrics: tuple[str, ...]
    version: str = "1.0"
    access: str = "read-only fictional counts"
    restrictions: str = "one call per scenario, no external access"
    errors: str = "reject invalid arguments, stop on execution or output error"
    status: str = "benchmark mock"

    def run(self, args: Contract) -> Contract:
        if type(args) is not self.inputs:
            raise ValueError("Wrong tool contract")
        try:
            result = self.implementation(self.inputs.model_validate(args.model_dump()))
            return self.outputs.model_validate(result.model_dump())
        except Exception as exc:
            raise RuntimeError("Tool execution or output validation failed") from exc


REGISTRY = MappingProxyType(
    {
        t.name: t
        for t in (
            Tool(
                "query_set_adoption",
                "Set penetration C2-002 or set usage share C2-001 in percent.",
                "Measure set reach or copy mix.",
                SetQuery,
                Adoption,
                adoption,
                ("C2-002", "C2-001"),
            ),
            Tool(
                "query_card_adoption",
                "Card inclusion C1-001 in percent or total copies C1-002. NOVA has 007 and 012. 脡ON has 001.",
                "Measure or rank printings.",
                CardQuery,
                Adoption,
                adoption,
                ("C1-001", "C1-002"),
            ),
            Tool(
                "explain_set_growth",
                "Explain weekly usage share change by printing in percentage points.",
                "Attribute observed change without causal claims.",
                Growth,
                Change,
                growth,
                ("C2-001",),
            ),
        )
    }
)


def lookup(name: str) -> Tool:
    if name not in REGISTRY:
        raise ValueError("Unknown tool")
    return REGISTRY[name]


def parameters(t: Tool) -> dict:
    return parameters_from_contract(t.inputs)


def parameters_from_contract(inputs: type[Contract]) -> dict:
    # Preserve constraints in descriptions for SDK versions that drop schema keywords.
    schema = inputs.model_json_schema()
    for prop in schema["properties"].values():
        if "anyOf" in prop:
            prop.update(prop.pop("anyOf")[0])
            prop.pop("default", None)
        hints = " ".join(f"{k}={prop[k]}" for k in ("minimum", "maximum", "default") if k in prop)
        if hints:
            prop["description"] = (prop.get("description", "") + " " + hints).strip()
    return schema


def schemas() -> dict:
    return {
        t.name: {
            "version": t.version,
            "tool": {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": parameters(t),
                },
            },
            "input": t.inputs.model_json_schema(),
            "output": t.outputs.model_json_schema(),
        }
        for t in REGISTRY.values()
    }
