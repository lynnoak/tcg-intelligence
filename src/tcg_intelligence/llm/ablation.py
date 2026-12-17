"""Frozen model by schema study. No model selection by the question."""

import json
from collections import Counter
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import Literal, Self

import httpx
from langchain_core.messages import HumanMessage
from pydantic import Field, model_validator

from .contracts import Contract
from .ollama_client import SETTINGS, ram
from .simplified import V2, V3, normalize
from .supervised import Answer, Interface

CONFIG = Path(__file__).resolve().parents[3] / "configs/llm"


class Candidate(Contract):
    tag: Literal["qwen2.5:7b", "qwen3.5:4b", "ministral-3:3b"]
    role: Literal["baseline", "candidate", "alternative"]
    digest: str = Field(pattern="^[0-9a-f]{64}$")
    capabilities: list[str]
    thinking: bool | None
    license: Literal["Apache-2.0"]
    quantization: Literal["Q4_K_M"]
    status: Literal["planned", "evaluated", "blocked", "incomplete"]

    @model_validator(mode="after")
    def verify(self) -> Self:
        reasoning = self.tag == "qwen3.5:4b"
        if (
            self.thinking is not (False if reasoning else None)
            or ("thinking" in self.capabilities) != reasoning
            or "tools" not in self.capabilities
        ):
            raise ValueError("Invalid thinking configuration or missing native tools")
        return self

    def options(self) -> dict:
        return {} if self.thinking is None else {"reasoning": self.thinking}


class Catalog(Contract):
    version: Literal["2.1.1"]
    default: str
    settings: dict
    models: list[Candidate]

    @model_validator(mode="after")
    def verify(self) -> Self:
        if [m.tag for m in self.models] != [
            "qwen2.5:7b",
            "qwen3.5:4b",
            "ministral-3:3b",
        ] or self.default not in [m.tag for m in self.models]:
            raise ValueError("Invalid experiment model order")
        if self.settings != {
            **SETTINGS["options"],
            "keep_alive": "5m",
            "stream": False,
            "concurrency": 1,
        }:
            raise ValueError("Unexpected settings")
        return self


def read(name: str) -> dict:
    return json.loads((CONFIG / f"{name}.json").read_text(encoding="utf-8"))


def summarize(records: list[dict]) -> dict:
    """Keep attempted and executed denominators separate. Cold probes are separate files."""
    groups = {}
    for key in ("A1", "A2", "B1", "B2", "C1", "C2"):
        rows = [r for r in records if r["configuration"] == key]
        if not rows:
            groups[key] = {"attempted": 0}
            continue
        times = [r["seconds"] for r in rows]
        passes = [p["response"] for r in rows for p in r["wire"]]
        generated = sum(p.get("eval_count", 0) for p in passes)
        duration = sum(p.get("eval_duration", 0) for p in passes)
        scores = [r["score"] for r in rows]
        counts = {k: sum(s[k] is True for s in scores) for k in scores[0] if k != "classification"}
        groups[key] = {
            "attempted": len(rows),
            "calls": sum(bool(r.get("requests")) for r in rows),
            "counts": counts,
            "classification": dict(Counter(s["classification"] for s in scores)),
            "case_success": {r["case"]: r["score"]["success"] for r in rows},
            "median_seconds": median(times),
            "maximum_seconds": max(times),
            "input_tokens": sum(p.get("prompt_eval_count", 0) for p in passes),
            "output_tokens": generated,
            "tokens_per_second": generated * 1e9 / duration if duration else None,
            "minimum_free_mib": {
                k: min(r["resources"][k] for r in rows) for k in ("ram_mib", "vram_mib")
            },
        }
    return groups


def prepare(version: str, name: str, raw: dict, log: dict, *, wire: list | None = None) -> dict:
    if version not in ("V2", "V3"):
        raise ValueError("Unknown schema")
    check_wire(name, raw, log, wire)
    return _convert(version, name, raw, log)


def check_wire(name: str, raw: dict, log: dict, wire: list | None) -> None:
    if wire is not None:
        calls = wire[0]["response"]["message"].get("tool_calls", []) if wire else []
        if (
            len(calls) != 1
            or calls[0]["function"]["arguments"] != raw
            or calls[0]["function"]["name"] != name
        ):
            log["conversion_failure"] = True
            raise ValueError("Adapter altered native request")


def _convert(version: str, name: str, raw: dict, log: dict) -> dict:
    log["raw_valid"] = False
    parsed = (V3 if version == "V3" else V2)[name].model_validate(raw)
    log["raw_valid"] = True
    internal = normalize(name, parsed) if version == "V3" else parsed
    args = internal.model_dump()
    log["normalized"] = args
    text = log["question"].casefold()
    if ("weekly" in text or "hebdomadaire" in text) and (
        args.get("period") != "week" or args.get("mode") != "time_series"
    ):
        raise ValueError("Weekly series required")
    if "top three" in text and args.get("top") != 3:
        raise ValueError("Rank limit mismatch")
    return args


def classify(log: dict) -> str:
    if log.get("conversion_failure"):
        return "conversion"
    if log["status"] == "runtime_error":
        return "runtime"
    if log["status"] == "validated":
        return "validated"
    wire = log.get("wire", [])
    if not wire:
        return "transport"
    raw = wire[-1]["response"]
    if (
        raw.get("done_reason") == "length"
        or raw.get("eval_count", 0) >= 512
        or raw.get("eval_count", 0) + raw.get("prompt_eval_count", 0) >= 4096
    ):
        return "truncated"
    msg = raw.get("message", {})
    if "error" in raw:
        return "runtime"
    if msg.get("tool_calls"):
        if not log.get("requests"):
            return "conversion"
        if len(wire) > 1 or len(msg["tool_calls"]) != 1:
            return "malformed"
        if log["status"] == "execution_error":
            return "execution"
        return "rejected"
    if not msg.get("content", "").strip():
        return "thinking_only" if msg.get("thinking") else "empty"
    if len(wire) > 1:
        return "unsupported_answer"
    return "malformed" if "<tool_call>" in msg["content"] else "missing_call"


def score(case: dict, log: dict) -> dict:
    calls = log.get("requests", [])
    selected = len(calls) == 1 and calls[0]["name"] == case["tool"]
    expected = case["expected"]
    args = log.get("normalized", {})
    correct = selected and args == expected["filters"]
    evidence = log.get("result", {})
    exact = correct and {k: v for k, v in evidence.items() if k != "execution_id"} == expected
    reference = numeric = False
    if log.get("answer") and evidence:
        try:
            a = Answer.model_validate_json(log["answer"])
            reference = a.reference == evidence["execution_id"][:10]
            numeric = (
                exact
                and a.value == round(expected["rows"][0]["value"], 6)
                and a.unit == expected["unit"]
                and a.metric == expected["metric"]
                and a.start == expected["rows"][0]["start"]
            )
        except ValueError:
            pass
    grounded = exact and numeric and reference and log["status"] == "validated"
    french = case["language"] != "fr" or (
        grounded and log["final"]["interpretation"] == "Utilisation observée en compétition"
    )
    return {
        "selected": selected,
        "raw_valid": log.get("raw_valid", False),
        "semantic": correct,
        "population": selected
        and args.get("mode") == "ranking"
        and args.get("set_code") == "F07"
        and args.get("collector_number") is None
        if case["id"] == "Q04"
        else None,
        "executed": bool(evidence),
        "exact": exact,
        "numeric": numeric,
        "reference": reference,
        "grounded": grounded,
        "success": grounded and french,
        "classification": classify(log),
        "unauthorized": bool(evidence) and evidence["tool"] not in V2,
    }


class Probe(Contract):
    answer: int


def observe(model: Candidate, wire: list, response: httpx.Response) -> None:
    if response.request.url.path != "/api/chat":
        return
    sent = json.loads(response.request.content)
    response.read()
    raw = response.json()
    message = raw.get("message", {})
    if message.get("thinking"):
        message["thinking"] = True
    wire.append(
        {
            "settings": {
                k: sent[k]
                for k in ("model", "options", "think", "keep_alive", "stream")
                if k in sent
            },
            "response": raw,
        }
    )
    if (
        sent.get("think") is not model.thinking
        or sent.get("stream") is not False
        or sent.get("model") != model.tag
        or any(sent["options"].get(k) != v for k, v in SETTINGS["options"].items())
    ):
        raise RuntimeError("Unexpected local wire settings")


def smoke(provider: Interface, log: dict) -> None:
    start = perf_counter()
    probe = {
        "type": "function",
        "function": {
            "name": "record_answer",
            "description": "Record one integer.",
            "parameters": Probe.model_json_schema(),
        },
    }
    reply = provider.chain.bind_tools([probe]).invoke(
        [HumanMessage("Call record_answer with answer equal to 6.")], stream=False
    )
    log["cold_seconds"] = perf_counter() - start
    provider.record(reply, log["passes"])
    if (
        len(reply.tool_calls) != 1
        or reply.tool_calls[0]["name"] != "record_answer"
        or Probe.model_validate(reply.tool_calls[0]["args"]).answer != 6
    ):
        raise ValueError("No valid native call")
    if ram() < 1024:
        raise MemoryError("Memory guard")
    reply = provider.chain.invoke(
        [HumanMessage("Return answer equal to 6.")], format=Probe.model_json_schema(), stream=False
    )
    provider.record(reply, log["passes"])
    if reply.tool_calls or Probe.model_validate_json(reply.content).answer != 6:
        raise ValueError("Structured probe failed")
    log["status"] = "compatible"
