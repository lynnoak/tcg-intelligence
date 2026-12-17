"""Single native call followed by one optional evidence interpretation."""

import json
import re
from collections.abc import Callable
from time import perf_counter

import httpx
import ollama

from .registry import lookup, schemas

PROMPT = """You are a fictional analytics assistant. Today is 2026-01-26. Answer in concise English.
For supported analytics use exactly one native tool. Never guess data. Default to the week 2026-01-12 inclusive to 2026-01-19 exclusive. Preserve collector strings and accents. Only pass documented fields. Ask for clarification if set or metric is unclear. Decline sales and inventory requests. For greetings, clarification or refusal respond directly without tools. After evidence, state requested values with units, signed changes and missing observations explicitly. No unsupported claims."""
TOOLS = [s["tool"] for s in schemas().values()]


def assess(case: dict, r: dict) -> dict:
    calls = r.get("calls", [])
    name = None
    if (
        isinstance(calls, list)
        and len(calls) == 1
        and isinstance(calls[0], dict)
        and isinstance(calls[0].get("function"), dict)
    ):
        name = calls[0]["function"].get("name")
    final = r.get("final", "")
    numbers = {
        float(x) for x in re.findall(r"(?<![\w.])[+-]?\d+(?:\.\d+)?", final.replace("−", "-"))
    }
    return {
        "selected": bool(name) and name == case["tool"],
        "semantic": bool(case["tool"])
        and name == case["tool"]
        and r.get("normalized") == case["args"],
        "facts_present": all(x in numbers for x in case["facts"]) if case["facts"] else None,
        "complete": bool(final),
    }


def scenario(case: dict, chat: Callable) -> dict:
    start = perf_counter()
    r = {"id": case["id"], "validation": "none", "passes": []}
    messages = [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": case["question"]},
    ]
    try:
        msg = chat(r["passes"], messages, tools=TOOLS)
        calls = r["calls"] = msg.get("tool_calls") or []
        if calls:
            r["validation"] = "rejected"
            if not isinstance(calls, list) or len(calls) != 1:
                raise ValueError("Only one tool allowed")
            f = calls[0]["function"]
            t = lookup(f["name"])
            args = t.inputs.model_validate(f["arguments"])
            r["normalized"] = args.model_dump()
            r["validation"] = "accepted"
            evidence = r["result"] = t.run(args).model_dump()
            messages.extend(
                [
                    msg,
                    {
                        "role": "tool",
                        "tool_name": t.name,
                        "content": json.dumps(evidence, ensure_ascii=False),
                    },
                ]
            )
            msg = chat(r["passes"], messages)
            if msg.get("tool_calls"):
                r["validation"] = "rejected follow-up"
                raise ValueError("Second call forbidden")
        if not msg.get("content", "").strip():
            raise ValueError("Missing answer")
        r["final"] = msg["content"]
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        RuntimeError,
        MemoryError,
        OSError,
        httpx.HTTPError,
        ollama.ResponseError,
    ) as exc:
        r["error"] = type(exc).__name__ + ": " + str(exc)[:400]
        r["runtime_error"] = (
            r["validation"] != "rejected" and r["validation"] != "rejected follow-up"
        )
    r["seconds"] = perf_counter() - start
    r["score"] = assess(case, r)
    return r
