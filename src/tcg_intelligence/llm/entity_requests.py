"""V4 flat references, independent scope extraction and bounded V2 planning."""

import re
from dataclasses import asdict
from typing import Literal

from pydantic import create_model

from ..entities import Catalog, detect, normalized
from .registry import parameters_from_contract
from .scope import constraints, verify
from .simplified import V2, V3, normalize, snapshot
from .supervised import outcome, present

CARD = "query_card_adoption"
V4 = {}
for tool, base in V3.items():
    fields = {"expansion_name": (str | None, None), "set_code": (str | None, None)}
    if tool == CARD:
        fields.update(
            card_name=(str | None, None),
            selection=(Literal["exact", "all", "latest", "clarify"], "exact"),
        )
    V4[tool] = create_model(base.__name__ + "V4", __base__=base, **fields)


def schema() -> dict:
    data = snapshot()
    data["version"] = "4.0"
    for entry in data["tools"]:
        f = entry["function"]
        f["parameters"] = parameters_from_contract(V4[f["name"]])
    return data


def scope(question: str, catalog: Catalog, printings: set, log: dict) -> tuple[str, list[dict]]:
    if catalog.provenance not in ("fiction-2", "synthetic fixture") or set(catalog.cards) != {
        ("PTCG", s, n) for s, n in printings
    }:
        raise ValueError("Invalid synthetic universe")
    text = normalized(question)
    quoted = re.findall(r'"([^"]+)"', text)
    if text.count('"') != 2 * len(quoted) or len(quoted) > 2:
        raise ValueError("Quote one card and optionally one expansion.")
    text = re.sub(r'"[^"]+"', " ", text)
    set_labels = set(catalog.sets.values())
    card_labels = set(catalog.cards.values())
    expansion, remaining = detect(text, set_labels)
    card, without_card = detect(text, card_labels)
    if expansion and card and detect(remaining, card_labels)[0] != card:
        raise ValueError("Overlapping names. Quote each exact label.")
    text = detect(without_card, set_labels)[1] if expansion else without_card
    for label in quoted:
        if label in {normalized(v) for v in catalog.sets.values()}:
            if expansion or label in {normalized(v) for v in catalog.cards.values()}:
                raise ValueError("Ambiguous expansion.")
            expansion = label
        elif card:
            raise ValueError("Specify one card name.")
        else:
            card = label
    code_pattern = r"\bf\d+\b"
    codes = {s.upper() for s in re.findall(code_pattern, text)}
    if len(codes) > 1:
        raise ValueError("Specify one expansion.")
    code = next(iter(codes), None)
    if expansion:
        code = catalog.expansion(expansion, code)
        if not codes:
            text += " " + code
    text = re.sub(code_pattern, lambda m: m[0].upper(), text)
    policy = "exact"
    questions = [text]
    if card:
        policies = {
            "all": r"\b(?:compare|comparison of|all (?:versions|printings))\b",
            "latest": r"\blatest (?:printing|version)\b",
            "clarify": r"\bclarify\b",
        }
        chosen = [k for k, p in policies.items() if re.search(p, text)]
        if len(chosen) > 1:
            raise ValueError("Conflicting selection policies.")
        policy = next(iter(chosen), "exact")
        if chosen:
            text = re.sub(policies[policy], " ", text)
        if re.search(r"\b(?:combined|aggregate|sum|together|all versions|latest version)\b", text):
            raise ValueError("Compare separate printings only.")
        pattern = (
            r"(?:\bprinting\s+|\bcollector number\s+|#|\bF\d{2}\s+)(?!\d{4}-)([\w-]*\d[\w-]*)\b"
        )
        # The synthetic question vocabulary uses decimal collector strings.
        numbers = set(re.findall(pattern, text))
        if len(numbers) > 1:
            raise ValueError("Conflicting collector numbers.")
        number = next(iter(numbers), None)
        resolution = catalog.resolve(card, code, number, policy)
        log["resolution"] = asdict(resolution)
        text = re.sub(pattern, " ", text)
        text = re.sub(r"\bF\d+\b", " ", text)
        if resolution.status != "resolved":
            if resolution.status in ("clarify", "limit"):
                log["choices"] = {
                    label: f"{text} {s} printing {n}"
                    for label, (_, s, n) in zip(resolution.labels, resolution.identities)
                }
                if len(resolution.identities) <= 5:
                    log["choices"]["All observed printings"] = (
                        f'{text} all printings of "{card}"'
                        + (f" {code}" if code else "")
                        + (f" #{number}" if number else "")
                    )
            raise ValueError(resolution.reason)
        questions = [f"{text} {s} printing {n}" for _, s, n in resolution.identities]
    elif re.search(r"\bfable\b|\ball (?:versions|printings)\b|\blatest printing\b", text):
        raise ValueError("Unknown or incomplete printing name.")
    log["selection"] = policy
    plans = [constraints(q, printings, {}) for q in questions]
    name = plans[0][0]
    if card and name != CARD:
        raise ValueError("Only card adoption permits printing selection.")
    return name, [args for _, args in plans]


def plan(name: str, raw: dict, catalog: Catalog, selection: str) -> list[dict]:
    data = V4[name].model_validate(raw).model_dump(exclude_none=True)
    expansion = data.pop("expansion_name", None)
    code = data.pop("set_code", None)
    if code is not None and not code.strip() or expansion is not None and not expansion.strip():
        raise ValueError("Empty expansion")
    if expansion or catalog.cards or catalog.sets:
        code = catalog.expansion(expansion, code)
    policy = data.pop("selection", "exact")
    if policy != selection:
        raise ValueError("Selection differs from question")
    card = data.pop("card_name", None)
    number = data.pop("collector_number", None)
    refs = [{"set_code": code}]
    if name == CARD:
        if data.get("top") is not None:
            if card is not None or number is not None or policy != "exact":
                raise ValueError("Ranking cannot select a printing")
        else:
            if policy != "exact" and not card:
                raise ValueError("Selection requires a name")
            match = catalog.resolve(card, code, number, policy)
            if match.status != "resolved":
                raise ValueError(match.reason)
            refs = [{"set_code": s, "collector_number": n} for _, s, n in match.identities]
    return [normalize(name, V3[name].model_validate({**data, **ref})).model_dump() for ref in refs]


def compare(tool: object, requests: list, printings: set, fr: bool) -> list:
    if not 1 <= len(requests) <= 5:
        raise ValueError("Invalid execution count")
    if any(type(r) is not V2[CARD] or r.mode == "ranking" for r in requests):
        raise ValueError("Compare only individual card requests")
    identities = [(r.set_code, r.collector_number) for r in requests]
    if identities != sorted(set(identities)) or not set(identities) <= printings:
        raise ValueError("Invalid comparison identities")
    scopes = [r.model_dump(exclude={"set_code", "collector_number"}) for r in requests]
    if any(s != scopes[0] for s in scopes):
        raise ValueError("Inconsistent comparison scope")
    rows = []
    for request in requests:
        args = request.model_dump()
        record = {"normalized": args, "outcome": outcome(), "status": "failed"}
        try:
            result = tool.run(request)
            verify(CARD, args, result, printings)
            record["outcome"].update(
                scope="verified_explicit_constraints",
                evidence="complete"
                if result.status not in ("partial", "unavailable")
                else result.status,
            )
            present(record, result, fr)
            record["result"] = result.model_dump()
        except (RuntimeError, ValueError, TypeError, KeyError, AttributeError) as exc:
            record["error"] = type(exc).__name__
        rows.append(record)
    return rows
