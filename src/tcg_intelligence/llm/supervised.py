"""One approved local analytics call, with optional checked interpretation."""

import json
import re
from collections.abc import Callable
from time import perf_counter
from typing import Literal

import httpx
import ollama
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_ollama import ChatOllama

from .analytics import Result, schemas
from .contracts import Contract
from .ollama_client import HOST, SETTINGS, Local, check, ram
from .presentation import category, legacy_view, render

MODEL = "qwen2.5:7b"
PROMPT = """You answer synthetic competitive deck questions. Call exactly one native tool for supported analytics. Use exact strings including leading zeros. Dates are ISO and end exclusive. Use total and single_entity unless ranking or time_series is requested. Never preselect a ranked entity. Penetration counts decks. Usage share counts copies. Forecasts are historical artifacts. For sales, inventory or unsupported requests reply only UNSUPPORTED. If ambiguous reply only CLARIFY.
After tool evidence return JSON copying reference, metric, unit, start and value from the first fact (empty value means null). Choose interpretation from observation, ranking, growth, forecast, anomaly or unavailable. Never extrapolate."""
TOOLS = schemas()["tools"]


class Answer(Contract):
    reference: str
    metric: str
    unit: str
    start: str
    value: float | None
    interpretation: Literal[
        "observation", "ranking", "growth", "forecast", "anomaly", "unavailable"
    ]


def compact(result: Result) -> dict:
    return {
        "reference": result.execution_id[:10],
        "metric": result.metric,
        "unit": result.unit,
        "status": result.status,
        "facts": [
            {
                "start": r.start,
                "set": r.set_code,
                "printing": r.collector_number,
                "value": round(r.value, 6) if r.value is not None else None,
            }
            for r in result.rows
        ],
        "growth": result.growth,
        "forecast": result.forecast,
        "anomaly": result.anomaly,
        "limitations": result.limitations,
    }


def evidence_text(result: Result) -> str:
    data = compact(result)
    return json.dumps(
        {
            k: v.model_dump() if isinstance(v, Contract) else v
            for k, v in data.items()
            if v is not None
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )


def validate_answer(result: Result, text: str, fr: bool = False) -> dict:
    a = Answer.model_validate_json(text)
    e = compact(result)
    first = e["facts"][0] if e["facts"] else {"start": result.filters.get("start"), "value": None}
    kind = category(result)
    if (a.reference, a.metric, a.unit, a.start, a.value, a.interpretation) != (
        e["reference"],
        result.metric,
        result.unit,
        first["start"],
        first["value"],
        kind,
    ):
        raise ValueError(
            "Answer does not match the evidence reference, metric, unit, period, value or interpretation."
        )
    return legacy_view(result, fr)


class Interface:
    def __init__(
        self,
        provider: str,
        local: Local,
        *,
        prompt: str = PROMPT,
        tools: list | None = None,
        chain_options: dict | None = None,
    ) -> None:
        self.prompt = prompt
        self.tools = TOOLS if tools is None else tools
        self.native = local
        self.chain = None
        if provider == "langchain":
            self.chain = ChatOllama(
                model=local.model,
                base_url=HOST,
                client_kwargs={"trust_env": False, "follow_redirects": False, "timeout": 90},
                keep_alive="5m",
                disable_streaming=True,
                **SETTINGS["options"],
                **(chain_options or {}),
            )
        elif provider != "native":
            raise ValueError("Unknown interface")

    def start(self, question: str, trace: list) -> tuple:
        if self.chain is None:
            history = [
                {"role": "system", "content": self.prompt},
                {"role": "user", "content": question},
            ]
            msg = self.native.chat(trace, history, tools=self.tools)
            return (
                [c["function"] for c in msg.get("tool_calls", [])],
                msg.get("content", ""),
                [*history, msg],
            )
        history = [SystemMessage(self.prompt), HumanMessage(question)]
        reply = self.chain.bind_tools(self.tools).invoke(history, stream=False)
        self.record(reply, trace)
        return (
            [{"name": t["name"], "arguments": t["args"]} for t in reply.tool_calls],
            reply.content,
            [*history, reply],
        )

    def record(self, reply: object, trace: list) -> None:
        raw = {
            **reply.response_metadata,
            "message": {
                "role": "assistant",
                "content": reply.content,
                "tool_calls": reply.tool_calls,
            },
        }
        trace.append({"response": raw})
        if reply.invalid_tool_calls:
            raise ValueError("Malformed tool response")
        check(raw)

    def finish(self, history: list, r: Result, trace: list) -> str:
        content = evidence_text(r)
        schema = Answer.model_json_schema()
        if self.chain is None:
            msg = self.native.chat(
                trace,
                [*history, {"role": "tool", "tool_name": r.tool, "content": content}],
                format=schema,
            )
            if msg.get("tool_calls"):
                raise ValueError("Additional call blocked")
            return msg["content"]
        message = ToolMessage(content, tool_call_id=history[-1].tool_calls[0]["id"], name=r.tool)
        reply = self.chain.invoke([*history, message], format=schema, stream=False)
        self.record(reply, trace)
        if reply.tool_calls:
            raise ValueError("Additional call blocked")
        return reply.content


def guard(question: str, args: dict) -> None:
    text = question.casefold()
    codes = set(re.findall(r"\bF[0-9]{2}\b", question))
    if codes and codes != {args.get("set_code")}:
        raise ValueError("Explicit set scope mismatch")
    dates = re.findall(r"\b[0-9]{4}-[0-9]{2}-[0-9]{2}\b", question)
    applied = [
        args[k] for k in ("start", "end", "previous", "current", "target_week", "week") if k in args
    ]
    if dates and dates != applied:
        raise ValueError("Explicit dates do not match tool boundaries")
    if args.get("collector_number") and not re.search(
        r"(?<!\w)" + re.escape(args["collector_number"]) + r"(?!\w)", question
    ):
        raise ValueError("Unrequested printing")
    bound = re.search(r"\btop\s*(\d+)\b", text)
    if bound and args.get("metric") != "top5_concentration" and int(bound[1]) != args.get("top"):
        raise ValueError("Requested rank limit mismatch")
    if re.search(r"\b(sales|inventory|ventes|stock)\b", text):
        raise ValueError("Unsupported market question")
    if (
        re.search(r"\b(rank|ranking|top\s*\d+|classement)\b", text)
        and args.get("mode") != "ranking"
        and args.get("metric") != "top5_concentration"
    ):
        raise ValueError("Ranking scope lost")
    if args.get("mode") == "ranking" and args.get("set_code") and args["set_code"] not in question:
        raise ValueError("Unrequested ranking filter")
    if "target_week" in args or "week" in args or "mode" in args:
        for words, metric in [
            (("usage share", "part d’utilisation"), "usage_share"),
            (("penetration", "pénétration"), "penetration_rate"),
            (("inclusion",), "inclusion_rate"),
            (("total copies",), "total_copies"),
        ]:
            if any(w in text for w in words) and args["metric"] != metric:
                raise ValueError("Requested KPI mismatch")


def outcome() -> dict:
    """Only independent evaluation can establish scope and task correctness."""
    return {
        "request": "rejected",
        "execution": "not_run",
        "availability": None,
        "presentation": "not_run",
        "scope": None,
        "interpretation": "not_requested",
        "success": None,
    }


def present(log: dict, result: Result, fr: bool = False) -> None:
    stages = log["outcome"]
    stages.update(
        request="validated",
        execution="succeeded",
        availability=result.status,
        presentation="failed",
    )
    log["status"] = "presentation_error"
    log["presentation"] = render(result, fr)
    stages["presentation"] = "rendered"
    log["status"] = "evidence_only"


def check_interpretation(log: dict, result: Result, text: str | None, fr: bool = False) -> None:
    """Store raw text only for diagnostics. Never expose a failed answer as final."""
    log["answer"] = text
    log["status"] = "unsupported_answer"
    if not text or not text.strip():
        log["outcome"]["interpretation"] = "missing"
        log["interpretation_error"] = log["error"] = "No interpretation returned"
        return
    try:
        final = validate_answer(result, text, fr)
    except ValueError as exc:
        log["outcome"]["interpretation"] = "invalid"
        log["interpretation_error"] = log["error"] = str(exc).splitlines()[0]
        return
    log["final"] = final
    log["interpretation"] = {"label": final["interpretation"], "reference": final["reference"]}
    log["outcome"]["interpretation"] = "validated"
    log["status"] = "validated"


def run(
    question: str,
    provider: Interface,
    registry: dict,
    *,
    prepare: Callable | None = None,
    interpret: bool = True,
) -> dict:
    start = perf_counter()
    log = {"question": question, "passes": [], "status": "invalid_request"}
    stages = log["outcome"] = outcome()
    fr = bool(re.search("en fran\u00e7ais|in french", question, re.IGNORECASE))
    try:
        if not question.strip() or len(question.encode()) > 600:
            raise ValueError("Expected a short question")
        calls, text, history = provider.start(question, log["passes"])
        log["requests"] = calls
        if not calls:
            direct = {"UNSUPPORTED": "unsupported", "CLARIFY": "clarify"}
            if text.strip() not in direct:
                raise ValueError("Empty or unsupported direct answer")
            stages["request"] = "no_tool"
            replies = {
                "UNSUPPORTED": (
                    "This question is outside the available analytics.",
                    "Cette question dépasse le périmètre des analyses disponibles.",
                ),
                "CLARIFY": (
                    "Please specify the entity, metric and observation dates.",
                    "Veuillez préciser la série ou la carte, la mesure et les dates.",
                ),
            }
            log.update(status=direct[text.strip()], final=replies[text.strip()][fr])
        else:
            if len(calls) != 1 or calls[0]["name"] not in registry:
                raise ValueError("Require one registered tool")
            tool = registry[calls[0]["name"]]
            request = calls[0]["arguments"]
            if prepare is not None:
                request = prepare(tool.name, request, log)
            args = tool.inputs.model_validate(request)
            log["normalized"] = args.model_dump()
            guard(question, log["normalized"])
            stages.update(request="validated", execution="failed")
            log["status"] = "execution_error"
            result = tool.run(args)
            log["result"] = result.model_dump()
            present(log, result, fr)
            if interpret:
                log["status"] = "unsupported_answer"
                stages["interpretation"] = "unavailable"
                if ram() < 1024:
                    raise MemoryError("Memory guard")
                check_interpretation(
                    log, result, provider.finish(history, result, log["passes"]), fr
                )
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
        log["error"] = (
            type(exc).__name__
            + ": "
            + (str(exc)[:280] if isinstance(exc, ValueError) else "Local execution failed")
        )
        if stages["interpretation"] == "unavailable":
            log["interpretation_error"] = log["error"]
        if isinstance(exc, (MemoryError, OSError, httpx.HTTPError, ollama.ResponseError)):
            log["status"] = "runtime_error"
    log["seconds"] = perf_counter() - start
    return log
