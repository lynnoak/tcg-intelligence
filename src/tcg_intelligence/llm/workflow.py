"""Supervised one-tool workflow. Historical evaluation still uses supervised.run."""

import json
import re
from functools import partial
from time import perf_counter

import httpx
import ollama

from ..entities import Catalog as Entities
from . import entity_requests as entities
from .ablation import Catalog, check_wire, observe, prepare, read
from .analytics import definitions, schemas
from .ollama_client import Local, ram
from .scope import constraints, verify
from .simplified import snapshot
from .supervised import Interface, check_interpretation, outcome, present

DEFAULT = "qwen3.5:4b"


def configure(model: str, schema: str, interface: str) -> Interface:
    catalog = Catalog.model_validate(read("models"))
    candidate = next(c for c in catalog.models if c.tag == model)
    local = Local(model)
    if not any(
        m.model == model and m.digest == candidate.digest for m in local.client.list().models
    ):
        raise ValueError("Missing or changed installed model")
    wire = []
    options = {
        **candidate.options(),
        "sync_client_kwargs": {"event_hooks": {"response": [partial(observe, candidate, wire)]}},
    }
    protocol = read("ablation_protocol")
    provider = Interface(
        interface,
        local,
        prompt=protocol["common"]
        + "\n"
        + (
            protocol["V3"]
            + " Copy the exact card_name including the full Fable label. Do not infer a number from a name. For explicit comparisons use selection=all, latest printing=latest, otherwise exact. Return one tool call."
            if schema == "V4"
            else protocol[schema]
        ),
        tools=entities.schema()["tools"]
        if schema == "V4"
        else (snapshot() if schema == "V3" else schemas())["tools"],
        chain_options=options,
    )
    provider.wire = wire if interface == "langchain" else None
    local.thinking = candidate.thinking
    return provider


def ask(
    question: str,
    provider: Interface,
    session: object,
    *,
    schema: str = "V3",
    repair: bool = True,
    interpret: bool = False,
    names: dict | None = None,
    catalog: Entities | None = None,
) -> dict:
    start = perf_counter()
    stages = outcome()
    log = {
        "question": question,
        "passes": [],
        "attempts": [],
        "outcome": stages,
        "status": "clarify",
        "calls": 0,
        "repair": "not_needed",
    }
    fr = bool(re.search("en français|in french", question, re.IGNORECASE))
    clarification = (
        "Veuillez préciser la série ou la carte, la mesure et les dates."
        if fr
        else "Please specify one exact entity or ranking, metric and observation period."
    )
    try:
        try:
            if not question.strip() or len(question.encode()) > 600:
                raise ValueError("Expected a short question")
            if schema == "V4":
                catalog = catalog or Entities.fiction(session.printings)
                name, expected_plan = entities.scope(question, catalog, session.printings, log)
                expected = expected_plan[0]
            elif names is None and '"' in question:
                # Exact fiction-2 labels from dashboard_demo._variable_deck only.
                names = {
                    f"Fable {s} {int(n)}": {(s, n)} for s, n in session.printings if n.isdecimal()
                }
            if schema != "V4":
                name, expected = constraints(question, session.printings, names or {})
        except (ValueError, OverflowError) as exc:
            stages["scope"] = "ambiguous_or_unsupported"
            log.update(
                final=str(exc).splitlines()[0] if schema == "V4" else clarification,
                error=str(exc).splitlines()[0],
            )
            return log
        stages["scope"] = "unverified"
        log["constraints"] = {"tool": name, "filters": expected}
        registry = definitions(session, include_threshold=True)
        prompt = question
        log["status"] = "invalid_request"
        for index in range(1 + int(bool(repair))):
            if ram() < 1024:
                raise MemoryError("Memory guard")
            attempt = {"status": "invalid", "requests": []}
            log["attempts"].append(attempt)
            log["calls"] += 1
            wire = getattr(provider, "wire", None)
            if wire is not None:
                wire.clear()
            try:
                calls, text, history = provider.start(prompt, log["passes"])
                attempt.update(requests=calls, text=text)
                if len(calls) != 1 or calls[0]["name"] not in registry:
                    raise ValueError("Return exactly one registered tool")
                selected = calls[0]["name"]
                raw = calls[0]["arguments"]
                attempt["question"] = question
                if schema == "V4":
                    check_wire(selected, raw, attempt, wire)
                    plan = entities.plan(selected, raw, catalog, log["selection"])
                    args = attempt["normalized"] = plan[0]
                    if plan != expected_plan:
                        raise ValueError("Printing plan differs from question")
                else:
                    args = prepare(schema, selected, raw, attempt, wire=wire)
                if (selected, args) != (name, expected):
                    stages["scope"] = "mismatch"
                    attempt["status"] = "mismatch"
                    raise ValueError("Explicit constraints differ")
                tool = registry[name]
                requests = [
                    tool.inputs.model_validate(item)
                    for item in (plan if schema == "V4" else [args])
                ]
                request = requests[0]
            except (ValueError, KeyError, TypeError, AttributeError, OverflowError) as exc:
                if "normalized" in attempt:
                    stages["scope"] = "mismatch"
                    attempt["status"] = "mismatch"
                attempt["error"] = str(exc).splitlines()[0][:160]
                log["repair"] = "failed" if index else "disabled"
                if index or not repair:
                    log.update(status="clarify", final=clarification)
                    return log
                log["repair"] = "attempted"
                rejected = attempt["requests"] or attempt.get("text") or log["passes"][-1:]
                prompt = (
                    question
                    + "\nRejected: "
                    + json.dumps(rejected, ensure_ascii=False)[:800]
                    + "\n"
                    + attempt["error"]
                    + ". Retry once using the bound schema. Required normalized scope: "
                    + json.dumps(log["constraints"], ensure_ascii=False)
                )
                if schema in ("V3", "V4") and "start" in expected:
                    prompt += (
                        "\nTranslate start and exclusive end into window='start/end'. "
                        "Use series only for time_series and top only for ranking. "
                        "Omit mode, period, start, end and nulls."
                    )
                continue
            finally:
                if wire is not None:
                    attempt["wire"] = wire.copy()
            attempt["status"] = "validated"
            if index:
                log["repair"] = "succeeded"
            break
        stages.update(
            scope="verified_explicit_constraints", request="validated", execution="failed"
        )
        log.update(status="execution_error", normalized=args)
        log["executions"] = len(requests)
        if len(requests) > 1:
            rows = entities.compare(tool, requests, session.printings, fr)
            log.update(comparison=rows, status="comparison", normalized=plan)
            stages.update(
                execution="partial" if any("error" in r for r in rows) else "succeeded",
                presentation="rendered",
            )
            return log
        result = tool.run(request)
        log.update(result=result.model_dump(), status="incomplete_evidence")
        stages.update(execution="succeeded", availability=result.status, evidence="invalid")
        verify(name, args, result, session.printings)
        stages["evidence"] = (
            "complete" if result.status not in ("partial", "unavailable") else result.status
        )
        present(log, result, fr)
        if interpret:
            stages["interpretation"] = "unavailable"
            if ram() < 1024:
                raise MemoryError("Memory guard")
            log["calls"] += 1
            check_interpretation(log, result, provider.finish(history, result, log["passes"]), fr)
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
            + (str(exc)[:200] if isinstance(exc, ValueError) else "Local execution failed")
        )
        if stages["interpretation"] == "unavailable":
            log["interpretation_error"] = log["error"]
        elif log["status"] == "invalid_request" or isinstance(exc, MemoryError):
            log["status"] = "runtime_error"
    finally:
        log["seconds"] = perf_counter() - start
    return log


def assess(case: dict, log: dict) -> dict:
    stages = log["outcome"]
    attempts = log["attempts"]
    initial = attempts[0] if attempts else {}
    calls = initial.get("requests", [])
    selected = len(calls) == 1 and calls[0]["name"] == case["tool"]
    refused = log["status"] in ("clarify", "unsupported") and stages["execution"] == "not_run"
    score = {
        "clarified": refused,
        "repair": log["repair"],
        "presentation": stages["presentation"],
        "calls": log["calls"],
    }
    if not case["tool"]:
        return dict(
            score,
            selected=None,
            initial=None,
            final=None,
            execution=None,
            complete=None,
            success=refused,
        )
    expected = case.get("expected", case)
    final = (
        log.get("normalized") == expected["filters"]
        and log.get("constraints", {}).get("tool") == case["tool"]
    )
    actual = {k: v for k, v in log.get("result", {}).items() if k != "execution_id"}
    if "expected" in case:
        execution = actual == expected
    else:
        execution = (
            final
            and actual.get("tool") == case["tool"]
            and [[r["set_code"], r["value"]] for r in actual.get("rows", [])] == case["rows"]
            and ("method" not in case or actual["forecast"]["method"] == case["method"])
            and (
                "anomaly" not in case
                or (actual["anomaly"], actual["threshold"]) == (case["anomaly"], case["threshold"])
            )
        )
    complete = stages.get("evidence") == "complete"
    success = (
        final
        and execution
        and complete
        and log.get("presentation", {}).get("language") == case["language"]
    )
    return dict(
        score,
        selected=selected,
        initial=selected
        and initial.get("normalized") == expected["filters"]
        and initial["status"] == "validated",
        final=final,
        execution=execution,
        complete=complete,
        success=success,
    )
