"""Run or inspect the bounded Portfolio Dataset v1 workflow."""

import argparse
import json
from datetime import date
from pathlib import Path

from bson import BSON
from pydantic import ValidationError
from pymongo.errors import PyMongoError

from tcg_intelligence.config import Settings
from tcg_intelligence.pipeline.portfolio_validation import generate_fixture, validate_pipeline
from tcg_intelligence.pipeline.synthetic import TARGET_PATTERN
from tcg_intelligence.storage import ingestion
from tcg_intelligence.storage.business_target import open_business_database
from tcg_intelligence.storage.mongodb import DatabaseCheckError, MongoDatabase, safe_diagnostic
from tcg_intelligence.storage.portfolio_evidence import PAYLOAD, read_portfolio
from tcg_intelligence.storage.retention import limitless_retention_block
from tcg_intelligence.validation.portfolio import (
    ARTIFACT_BUDGET_MIB,
    MONGODB_BUDGET_MIB,
    REQUEST_LIMIT,
)


def _resources(db: MongoDatabase, directory: Path) -> dict:
    stats = db.command("dbStats")
    evidence_bytes = sum((directory / name).stat().st_size for name in (PAYLOAD, "manifest.json"))
    return {
        "logical_database_bytes": stats["dataSize"],
        "allocated_collection_bytes": stats["storageSize"],
        "allocated_index_bytes": stats["indexSize"],
        "allocated_database_bytes": stats["totalSize"],
        "minimized_artifact_bytes": evidence_bytes,
        "within_mongodb_target": stats["totalSize"] <= MONGODB_BUDGET_MIB * 1024**2,
        "within_artifact_target": evidence_bytes <= ARTIFACT_BUDGET_MIB * 1024**2,
    }


def main() -> int:
    """Preflight local evidence or apply through the existing guarded loader."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=["synthetic", "authorized"])
    parser.add_argument("--evidence-dir", required=True, type=Path)
    parser.add_argument(
        "--end", type=date.fromisoformat, help="Exclusive Monday for a new authorized acquisition"
    )
    parser.add_argument("--target")
    parser.add_argument(
        "--policy", choices=["synthetic", "real_local_research", "real_public", "real_commercial"]
    )
    parser.add_argument(
        "--replay",
        action="store_true",
        help="Require existing minimized evidence. Never contact external APIs.",
    )
    parser.add_argument("--max-pages", type=int, default=45)
    parser.add_argument("--request-budget", type=int, default=REQUEST_LIMIT)
    intent = parser.add_mutually_exclusive_group(required=True)
    intent.add_argument("--dry-run", action="store_true")
    intent.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    synthetic = args.mode == "synthetic"
    if synthetic:
        import re

        if args.end is not None or (
            args.apply and not re.fullmatch(TARGET_PATTERN, args.target or "")
        ):
            parser.error("Synthetic apply requires a fresh synthetic target and uses fixed dates.")
    elif args.target != "tcg_intelligence":
        parser.error("Authorized mode requires the dedicated project database name.")
    if not 1 <= args.request_budget <= REQUEST_LIMIT or not 1 <= args.max_pages <= REQUEST_LIMIT:
        parser.error("Page and request allowances must be between 1 and 200.")
    try:
        settings = Settings()
        parent = settings.project_root / "data" / "processed"
        directory = (settings.project_root / args.evidence_dir).absolute()
        if (
            directory.resolve() != directory
            or not directory.is_relative_to(parent)
            or directory == parent
        ):
            parser.error(
                "Use a new or existing non-redirected directory under project data/processed."
            )
        if not synthetic:
            from tcg_intelligence.pipeline.research import execute

            policy = args.policy or settings.data_use_policy
            blocker = limitless_retention_block(policy, portfolio=True)
            if blocker:
                print(f"[BLOCKED] {blocker}")
                return 3
            return execute(settings.model_copy(update={"data_use_policy": policy}), args, directory)
        if args.replay or args.policy not in (None, "synthetic"):
            parser.error("Synthetic mode cannot replay or use a real policy.")
        if not directory.exists():
            directory.parent.mkdir(parents=True, exist_ok=True)
            generate_fixture(directory)
        elif args.apply:
            parser.error("Synthetic apply requires a new evidence directory and built-in fixtures.")
        manifest, artifact = read_portfolio(directory)
        if manifest.context != "synthetic":
            raise ValueError("Synthetic evidence required.")
        report = {
            "context": manifest.context,
            "batch_id": artifact.batch_id,
            "counts": artifact.counts,
            "logical_batch_bson_bytes": sum(
                len(BSON.encode(row))
                for rows in ingestion._documents(artifact, manifest.processed_at).values()
                for row in rows
            ),
            "cohort_groups": len(artifact.batch.groups),
            "request_attempts": len(manifest.requests),
            "coverage": artifact.batch.portfolio_coverage,
            "storage_blocker": None,
            "policy": "synthetic",
        }
        if args.apply:
            with open_business_database(settings) as main_database:
                report["validation"] = validate_pipeline(main_database, args.target, directory)
                target = main_database.client[args.target]
                report["resources"] = _resources(target, directory)
        print(json.dumps(report, indent=2))
        return 0
    except (DatabaseCheckError, PyMongoError) as error:
        print(f"[ERROR] {safe_diagnostic(error)}")
        return 1
    except (ValueError, ValidationError, OSError, RuntimeError):
        print("[ERROR] Portfolio evidence or workflow verification failed.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
