"""Verify and plan a named normalized acquisition locally."""

import argparse
import json

from pydantic import ValidationError

from tcg_intelligence.config import Settings
from tcg_intelligence.storage.artifact_reader import ArtifactError, read_artifacts
from tcg_intelligence.storage.retention import limitless_retention_block


def main() -> int:
    """Run offline preflight and enforce the unresolved Limitless retention decision."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--normalization-id", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        settings = Settings()
        batch = read_artifacts(
            settings.raw_data_dir / "limitless",
            settings.interim_data_dir / "limitless",
            args.run_id,
            args.normalization_id,
        )
    except ArtifactError as error:
        print(f"[ERROR] {error}")
        return 1
    except (ValidationError, ValueError, OSError):
        print("[ERROR] Normalized input, source evidence or project settings failed validation.")
        return 1
    print(
        json.dumps(
            {
                "batch_id": batch.batch_id,
                "expected_counts": batch.counts,
                "excluded_count": batch.excluded,
                "reference_counts": batch.references,
                "database_writes": 0,
            },
            sort_keys=True,
        )
    )
    if args.apply:
        print(f"[BLOCKED] {limitless_retention_block()}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
