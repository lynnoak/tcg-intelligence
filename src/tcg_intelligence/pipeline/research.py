"""Explicit, private Portfolio v1 workflow. Never stores original API responses."""

import json
import shutil
import time
from argparse import Namespace
from collections import Counter, defaultdict, deque
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
from bson import BSON

from tcg_intelligence.adapters.card_clients import (
    LimitlessPlay,
    RequestBudget,
    SourceReadError,
    TCGdex,
)
from tcg_intelligence.adapters.card_matching import MAPPINGS, Printing, match_printings
from tcg_intelligence.adapters.card_sampling import Pilot
from tcg_intelligence.adapters.portfolio_acquisition import acquire_portfolio
from tcg_intelligence.config import Settings
from tcg_intelligence.ml.artifacts import digest, read, write
from tcg_intelligence.storage import ingestion
from tcg_intelligence.storage.business_target import open_business_database
from tcg_intelligence.storage.collections import initialize_schema
from tcg_intelligence.storage.portfolio_evidence import read_portfolio
from tcg_intelligence.storage.retention import RESEARCH
from tcg_intelligence.validation.portfolio import (
    ARTIFACT_BUDGET_MIB,
    MONGODB_BUDGET_MIB,
    REQUEST_LIMIT,
)

from .synthetic import main_counts

END = date(2026, 12, 7)
START = END - timedelta(weeks=13)
DB_LIMIT = MONGODB_BUDGET_MIB * 1024**2
FILE_LIMIT = ARTIFACT_BUDGET_MIB * 1024**2


def paths(settings: Settings) -> tuple[Path, Path]:
    root = settings.project_root / "data/processed/portfolio"
    return root / "portfolio-v1", root / "private-v1"


def size(*folders: Path) -> int:
    return sum(f.stat().st_size for p in folders for f in p.rglob("*") if f.is_file())


def catalog(api: TCGdex, labels: dict, observations: dict) -> dict:
    numbers = defaultdict(set)
    for e in observations["events"]:
        for s in e["standings"]:
            for c in s["cards"]:
                if c["set_code"] and c["collector_number"]:
                    numbers[c["set_code"]].add(c["collector_number"])
    matches = []
    errors = {}
    for code in sorted(numbers, key=lambda k: -len(numbers[k])):
        if code not in MAPPINGS:
            continue
        mapping = MAPPINGS[code]
        try:
            inventory = api.set(mapping.catalog_id)
            source = [
                Printing(n, tuple(sorted(labels.get((code, n), ())))) for n in sorted(numbers[code])
            ]
            for match in match_printings(source, mapping, inventory):
                item = asdict(match)
                item["release_date"] = (
                    match.release_date.isoformat() if match.release_date else None
                )
                matches.append(item)
        except (ValueError, SourceReadError) as error:
            errors[code] = (
                str(error) if isinstance(error, SourceReadError) else "Catalog validation failed"
            )
            if api.budget.denied or len(api.budget.attempts) >= api.budget.maximum:
                break
    return {
        "sets": sorted(numbers),
        "printings": sum(map(len, numbers.values())),
        "matches": matches,
        "errors": errors,
    }


def acquire(
    settings: Settings, args: Namespace, directory: Path, private: Path, plan: dict
) -> None:
    private.mkdir(parents=True, exist_ok=False)
    summary = {}
    labels = {}
    now = datetime.now(UTC)
    run = f"{now:%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}"
    execution = {**plan, "acquisition_id": run, "weekly": summary, "waits": []}

    def save() -> None:
        execution["attempts"] = [asdict(x) for x in budget.attempts]
        write(private / "execution.json", execution)

    def wait(seconds: float) -> None:
        execution["waits"].append(seconds)
        save()
        time.sleep(seconds)

    recent = deque()

    def before(request: httpx.Request) -> None:
        save()
        if request.url.host == "play.limitlesstcg.com":
            if len(recent) >= 50:
                delay = 301 - (time.monotonic() - recent.popleft())
                if delay > 0:
                    wait(delay)
            recent.append(time.monotonic())

    with httpx.Client(
        headers={"User-Agent": settings.http_user_agent}, event_hooks={"request": [before]}
    ) as client:
        budget = RequestBudget(
            client, maximum=args.request_budget, timeout=settings.http_timeout, sleep=wait
        )
        try:
            manifest, stop = acquire_portfolio(
                LimitlessPlay(budget),
                Pilot.portfolio(END),
                directory,
                context="real",
                acquisition_id=run,
                acquired_at=now,
                pages=args.max_pages,
                summary=summary,
                labels=labels,
            )
            execution["stop"] = stop
            execution["payload_sha256"] = manifest.payload_sha256
            if stop or not manifest.candidates:
                print(stop or "No candidates in the frozen window.")
                return
            data = catalog(TCGdex(budget), labels, read(directory / "observations.json"))
            write(private / "catalog.json", data)
            execution["catalog_sha256"] = digest(private / "catalog.json")
        finally:
            save()


def execute(settings: Settings, args: Namespace, directory: Path) -> int:
    expected, private = paths(settings)
    if (
        settings.data_use_policy != RESEARCH
        or args.target != "tcg_intelligence"
        or directory != expected
        or private.resolve() != private
        or args.end not in (None, END)
        or not 1 <= args.request_budget <= REQUEST_LIMIT
        or not 1 <= args.max_pages <= 45
    ):
        raise ValueError("Invalid private research scope.")
    plan = {
        "policy": RESEARCH,
        "start": str(START),
        "end_exclusive": str(END),
        "target": args.target,
        "request_limit": args.request_budget,
        "pages": args.max_pages,
        "candidate_limit": 65,
        "standing_limit": 4160,
        "database_limit": DB_LIMIT,
        "artifact_limit": FILE_LIMIT,
        "retention": "private minimized observations only",
    }
    if args.replay and not directory.exists():
        raise ValueError("Replay requires existing minimized evidence.")
    if not directory.exists() and args.end != END:
        raise ValueError("Supply the frozen exclusive end.")
    if args.dry_run and not directory.exists():
        print(
            json.dumps(
                {
                    **plan,
                    "action": "replay"
                    if directory.exists()
                    else "acquire, validate, ingest and verify",
                },
                indent=2,
            )
        )
        return 0
    if args.dry_run:
        manifest, artifact = read_portfolio(directory)
        if manifest.context != "real" or manifest.end_exclusive != END:
            raise ValueError("Evidence scope mismatch.")
        print(
            json.dumps(
                {
                    **plan,
                    "action": "replay",
                    "batch_id": artifact.batch_id,
                    "counts": artifact.counts,
                }
            )
        )
        return 0
    with open_business_database(settings) as db:
        if (
            db.name != args.target
            or db.client.address != ("127.0.0.1", 27018)
            or db.command("dbStats")["totalSize"] >= DB_LIMIT
        ):
            raise ValueError("Unexpected database or allocation.")
    if not directory.exists():
        if (
            args.replay
            or private.exists()
            or shutil.disk_usage(settings.project_root).free < FILE_LIMIT + DB_LIMIT
        ):
            raise ValueError("Previous run or insufficient disk space.")
        acquire(settings, args, directory, private, plan)
    execution = read(private / "execution.json")
    if (
        len(execution["attempts"]) > min(execution["request_limit"], REQUEST_LIMIT)
        or execution.get("stop")
        or not (private / "catalog.json").exists()
    ):
        print("Incomplete acquisition. Publication withheld.")
        return 1
    manifest, artifact = read_portfolio(directory)
    if (
        manifest.context != "real"
        or manifest.end_exclusive != END
        or digest(private / "catalog.json") != execution["catalog_sha256"]
        or execution["policy"] != RESEARCH
        or execution["acquisition_id"] != manifest.acquisition_id
        or execution["payload_sha256"] != manifest.payload_sha256
    ):
        raise ValueError("Real cohort evidence mismatch.")
    logical = sum(
        len(BSON.encode(r))
        for rows in ingestion._documents(artifact, manifest.processed_at).values()
        for r in rows
    )
    if logical > DB_LIMIT or size(directory, private) > FILE_LIMIT:
        raise ValueError("Portfolio size exceeds budget.")
    with open_business_database(settings) as db:
        initialize_schema(db)
        load = ingestion.load_batch(db, artifact, max_allocated_bytes=DB_LIMIT)
        proof = ingestion.verify_batch(db, artifact)
        stats = db.command("dbStats")
        report = {
            "policy": RESEARCH,
            "database": db.name,
            "batch_id": artifact.batch_id,
            "cohort": manifest.acquisition_id,
            "logical_bson": logical,
            "storage": {k: stats[k] for k in ("dataSize", "storageSize", "indexSize", "totalSize")},
            "collections": main_counts(db),
            "load": load,
            "proof": proof,
            "attempts": len(execution["attempts"]),
            "http": dict(Counter(str(a["status"]) for a in execution["attempts"])),
        }
        name = "replay" if (private / "publication.json").exists() else "publication"
        write(private / f"{name}.json", report)
        print(json.dumps(report, indent=2))
    return 0
