"""Profile a verified local Limitless acquisition without network or database access."""

import argparse
import json

from pydantic import ValidationError

from tcg_intelligence.adapters.limitless_profiling import profile_acquisition
from tcg_intelligence.config import Settings
from tcg_intelligence.profiling import ProfilingLimits


def main() -> int:
    """Run offline profiling for the requested acquisition."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run-id", required=True, help="Identifier of the archived acquisition run"
    )
    parser.add_argument(
        "--retention-per-field",
        type=int,
        default=10_000,
        help="Per-path distinct and numeric retention ceilings; global limits still apply",
    )
    args = parser.parse_args()
    try:
        settings = Settings()
        destination = profile_acquisition(
            settings.raw_data_dir / "limitless",
            settings.interim_data_dir / "limitless",
            args.run_id,
            ProfilingLimits(
                max_distinct_per_field=args.retention_per_field,
                max_numeric_per_type=args.retention_per_field,
            ),
        )
    except (OSError, ValueError, ValidationError) as error:
        print(f"[ERROR] Limitless profiling failed: {error}")
        return 1
    summary = json.loads((destination / "profiling_summary.json").read_bytes())
    print(f"[INFO] Local output: {destination}")
    print(f"[INFO] Profiling complete: {summary['complete']}")
    print(f"[INFO] Entity counts: {summary['entity_counts']}")
    print(f"[INFO] Profile limit scopes: {len(summary['profile_limits'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
