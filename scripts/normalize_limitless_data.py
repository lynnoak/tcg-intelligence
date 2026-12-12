"""Normalize verified Limitless snapshots offline without accessing MongoDB."""

import argparse
import json

from pydantic import ValidationError

from tcg_intelligence.config import Settings
from tcg_intelligence.normalization.workflow import write_normalization


def main() -> int:
    """Normalize one named local run and report its output path."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run-id", required=True, help="Identifier of the archived acquisition run"
    )
    args = parser.parse_args()
    try:
        settings = Settings()
        output = write_normalization(
            settings.raw_data_dir / "limitless",
            settings.interim_data_dir / "limitless",
            args.run_id,
        )
    except ValidationError:
        print("[ERROR] A normalized record or setting failed strict validation.")
        return 1
    except (ValueError, OSError) as error:
        print(f"[ERROR] Normalization failed: {error}")
        return 1
    summary = json.loads((output / "normalization_summary.json").read_bytes())
    print(f"[INFO] Local output: {output}")
    print(f"[INFO] Entity counts: {summary['entity_counts']}")
    print(f"[INFO] Dispositions: {summary['disposition_totals']}")
    print(f"[INFO] Issues by severity: {summary['issues_by_severity']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
