"""Query six source-based adoption metrics from the guarded local synthetic database."""

import argparse
import json
import re
from datetime import date
from pathlib import Path

from pydantic import ValidationError
from pymongo.errors import PyMongoError

from tcg_intelligence.config import Settings
from tcg_intelligence.metrics.adoption import METRICS, AdoptionQuery, query_adoption
from tcg_intelligence.pipeline.synthetic import TARGET_PATTERN
from tcg_intelligence.storage.business_target import open_business_database
from tcg_intelligence.storage.mongodb import DatabaseCheckError, safe_diagnostic
from tcg_intelligence.storage.portfolio_evidence import read_portfolio


def main() -> int:
    """Write privacy-safe JSON result rows from an explicitly named synthetic database."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic-database", required=True)
    parser.add_argument("--metric", required=True, choices=METRICS)
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    parser.add_argument("--game", default="PTCG")
    parser.add_argument("--format", default="STANDARD", help="Format ID or all")
    parser.add_argument(
        "--mode", default="online", choices=["online", "in_person", "unknown", "all"]
    )
    parser.add_argument("--period", default="total", choices=["total", "week", "month"])
    parser.add_argument("--set-code")
    parser.add_argument("--collector-number")
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument(
        "--portfolio-evidence", type=Path, help="Verified synthetic minimized evidence directory"
    )
    options = vars(parser.parse_args())
    target = options.pop("synthetic_database")
    evidence_path = options.pop("portfolio_evidence")
    if not re.fullmatch(TARGET_PATTERN, target):
        parser.error("Choose an explicitly owned synthetic integration database.")
    for key in ("format", "mode"):
        if options[key] == "all":
            options[key] = None
    try:
        query = AdoptionQuery(**options)
        settings = Settings()
        scope = {}
        if evidence_path is not None:
            manifest, artifact = read_portfolio(settings.project_root / evidence_path)
            if manifest.context != "synthetic":
                raise ValueError("Synthetic query mode requires synthetic portfolio evidence.")
            scope = {
                "acquisition_id": manifest.acquisition_id,
                "portfolio_coverage": artifact.batch.portfolio_coverage,
            }
        with open_business_database(settings) as main_database:
            database = main_database.client[target]
            marker = database.project_metadata.find_one({"_id": "test-owner"})
            if (
                marker is None
                or marker.get("project_name") != "tcg-intelligence"
                or marker.get("purpose") != "synthetic-ingestion-validation"
            ):
                raise DatabaseCheckError(
                    "The synthetic database ownership marker was not verified."
                )
            report = query_adoption(database, query, **scope)
        print(json.dumps({"evidence_context": "synthetic", "database": target, **report}, indent=2))
    except (DatabaseCheckError, PyMongoError) as error:
        print(f"[ERROR] {safe_diagnostic(error)}")
        return 1
    except (ValueError, ValidationError, OSError):
        print("[ERROR] Invalid analytics inputs or source data.")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
