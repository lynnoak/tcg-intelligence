"""Inspect the dedicated MongoDB schema and published observations without writes."""

import argparse
import json

from pydantic import ValidationError
from pymongo.errors import PyMongoError

from tcg_intelligence.config import Settings
from tcg_intelligence.storage.artifact_reader import ArtifactError, read_artifacts
from tcg_intelligence.storage.business_target import open_business_database
from tcg_intelligence.storage.collections import inspect_schema
from tcg_intelligence.storage.ingestion import verify_batch
from tcg_intelligence.storage.inspection import inspect_observations
from tcg_intelligence.storage.mongodb import DatabaseCheckError, safe_diagnostic


def main() -> int:
    """Verify an explicitly named published batch or inspect the latest coherent groups."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id")
    parser.add_argument("--normalization-id")
    args = parser.parse_args()
    if bool(args.run_id) != bool(args.normalization_id):
        parser.error("--run-id and --normalization-id must be supplied together")
    try:
        settings = Settings()
        batch = (
            read_artifacts(
                settings.raw_data_dir / "limitless",
                settings.interim_data_dir / "limitless",
                args.run_id,
                args.normalization_id,
            )
            if args.run_id
            else None
        )
        with open_business_database(settings) as database:
            inspect_schema(database)
            output = inspect_observations(database, acquisition_id=args.run_id)
            if batch:
                output["batch_verification"] = verify_batch(database, batch)
            print(json.dumps(output, sort_keys=True))
    except ArtifactError as error:
        print(f"[ERROR] {error}")
        return 1
    except (DatabaseCheckError, PyMongoError, ValidationError, ValueError, OSError) as error:
        print(f"[ERROR] {safe_diagnostic(error)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
