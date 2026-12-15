"""Bounded metadata-only refresh for the published private research cohort."""

import re
from datetime import UTC, datetime
from pathlib import Path

import httpx

from tcg_intelligence.adapters.card_clients import RequestBudget, TCGdex
from tcg_intelligence.config import Settings
from tcg_intelligence.ml.artifacts import digest, read, write

from .research import RESEARCH, paths

VERSION = "catalog-v2"
INDEX = "https://limitlesstcg.com/cards"
RUN = "20261214T154825Z-6a573c77"


def location(settings: Settings) -> Path:
    base = paths(settings)[1]
    if (
        settings.data_use_policy != RESEARCH
        or base.resolve() != base
        or read(base / "publication.json")["cohort"] != RUN
    ):
        raise ValueError("Private Portfolio v1 required.")
    return base / VERSION


def fetch(settings: Settings, ids: list[str]) -> None:
    """Reserve each wire attempt before sending. Never request tournament or pricing routes."""
    root = location(settings)
    original = read(root.parent / "execution.json")
    if len(original["attempts"]) != 153:
        raise ValueError("Unexpected original budget.")
    root.mkdir(exist_ok=True)
    file = root / "requests.json"
    if not file.exists():
        write(file, [{"manual_review": INDEX, "date": "2026-12-14"}])
    attempts = read(file)
    for key in ids:
        if not re.fullmatch(r"[a-zA-Z0-9_-]+(?:\.[0-9][a-z]?)?", key):
            raise ValueError("Invalid catalog key.")
        out = root / (key + ".json")
        if out.exists():
            continue
        if not 1 <= len(attempts) < 47 or any(x.get("status") in (401, 403, 451) for x in attempts):
            raise ValueError("Catalog budget or access stop.")
        attempts.append({"key": key, "at": datetime.now(UTC).isoformat()})
        write(file, attempts)
        with httpx.Client(headers={"User-Agent": settings.http_user_agent}) as client:
            budget = RequestBudget(client, maximum=1, timeout=settings.http_timeout, retries=0)
            api = TCGdex(budget)
            try:
                payload = api.sets() if key == "index" else api.set(key)
            finally:
                if budget.attempts:
                    attempt = budget.attempts[0]
                    attempts[-1].update(
                        status=attempt.status, response_sha256=attempt.response_sha256
                    )
                    write(file, attempts)
            write(out, payload)
            attempts[-1]["sha256"] = digest(out)
            write(file, attempts)
            if budget.remaining_wait:
                raise ValueError("Stop for provider pacing.")


# The independent source index and named printing anchors must agree with each inventory.
REVIEWED = {
    "ASC": ("me02.5", "1"),
    "BLK": ("sv10.5b", "19"),
    "CRI": ("me04", "1"),
    "DLR": ("me06", "10"),
    "MEE": ("mee", "1"),
    "MEG": ("me01", "1"),
    "MEP": ("mep", "38"),
    "PBL": ("me05", "10"),
    "PFL": ("me02", "10"),
    "POR": ("me03", "1"),
    "PRE": ("sv08.5", "109"),
    "SFA": ("sv06.5", "10"),
    "SVI": ("sv01", "171"),
    "SVP": ("svp", "149"),
    "TEF": ("sv05", "10"),
    "WHT": ("sv10.5w", "13"),
    "30C": ("30th", "1"),
}


def enrich(root: Path) -> dict:
    from collections import Counter
    from dataclasses import asdict

    from tcg_intelligence.adapters.card_matching import Printing, SetMapping, match_printings

    attempts = read(root / "requests.json")
    if len(attempts) > 47:
        raise ValueError("Exceeded research budget.")
    for item in attempts:
        if "key" in item and digest(root / (item["key"] + ".json")) != item["sha256"]:
            raise ValueError("Catalog evidence changed.")
    labels = {x["manual_review"]: x["label"] for x in attempts if "label" in x}
    index = {r["id"]: r["name"] for r in read(root / "index.json")}
    result = read(root.parent / "catalog.json")
    rows = read(root.parent / "analytics.json")["total"][0]["rows"]
    copies = {(r["set"], r["number"]): r["C1-002"] for r in rows if r["number"]}
    for code, (key, anchor) in REVIEWED.items():
        inv = read(root / (key + ".json"))
        mapping = SetMapping(code, key, index[key], anchor)
        numbers = [n for c, n in copies if c == code]
        if (
            mapping.reference not in labels
            or anchor not in numbers
            or any(
                x["localId"].isdigit() and not re.fullmatch(r"[0-9]{3}", x["localId"])
                for x in inv["cards"]
            )
        ):
            raise ValueError("Unreviewed inventory numbering.")
        source = [
            Printing(n, (labels[ref],) if (ref := f"{INDEX}/{code}/{n}") in labels else ())
            for n in numbers
        ]
        matches = match_printings(source, mapping, inv, reviewed_inventory=True)
        for match in matches:
            row = asdict(match)
            n = match.original_number
            if (n == anchor or (code == "30C" and n.isdigit() and int(n) <= 30)) and (
                not match.card_name or labels.get(f"{INDEX}/{code}/{n}") != match.card_name
            ):
                raise ValueError("Source anchor or overlapping subset mismatch.")
            row["catalog_date"] = inv.get("releaseDate")
            row["release_date"] = (
                None
                if code in ("MEP", "SVP")
                else "2025-07-18"
                if code in ("BLK", "WHT")
                else inv.get("releaseDate")
            )
            result["matches"].append(row)
    found = {(r["source_set_code"], r["original_number"]): r for r in result["matches"]}
    if found.keys() != copies.keys() or len(found) != len(result["matches"]):
        raise ValueError("Changed source identities.")
    result.update(
        version=VERSION,
        run=RUN,
        ledger=digest(root / "requests.json"),
        rule="Independent named anchor and uniform three-digit inventory. Exact first, unique padding, reject conflicting labels. No shared promo date.",
        counts=dict(Counter(r["status"] for r in found.values())),
        unresolved=[list(k) for k, r in found.items() if not r["card_name"]],
        named_copies=sum(copies[k] for k, r in found.items() if r["card_name"]),
    )
    write(root / "catalog.json", result)
    return result
