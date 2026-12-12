"""Run the guarded Limitless data processing pipeline."""

import argparse
from pathlib import Path

from pydantic import ValidationError

from tcg_intelligence.config import Settings
from tcg_intelligence.metrics.registry import ROOT
from tcg_intelligence.pipeline.models import Inputs
from tcg_intelligence.pipeline.runner import ConfigurationError, run_pipeline


def main() -> int:
    """Parse explicit inputs and report the terminal status of every stage."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode", required=True, choices=["synthetic", "local-analysis", "authorized-ingestion"]
    )
    parser.add_argument("--provider", choices=["limitless_play"], default="limitless_play")
    parser.add_argument("--game", choices=["PTCG"], default="PTCG")
    parser.add_argument("--evidence-context", required=True, choices=["synthetic", "h1"])
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--run-id")
    parser.add_argument("--normalization-id")
    parser.add_argument("--profile-id")
    parser.add_argument("--target-database")
    parser.add_argument(
        "--reuse-from", help="Explicit synthetic pipeline execution ID in the same output directory"
    )
    parser.add_argument(
        "--interrupt",
        action="store_true",
        help="Exercise a recoverable failure on a fresh synthetic target",
    )
    intent = parser.add_mutually_exclusive_group(required=True)
    intent.add_argument("--dry-run", dest="intent", action="store_const", const="dry-run")
    intent.add_argument("--apply", dest="intent", action="store_const", const="apply")
    arguments = parser.parse_args()
    try:
        settings = Settings()
        if settings.project_root != ROOT:
            raise ConfigurationError(
                "The pipeline output root must be the current project checkout."
            )
        manifest = run_pipeline(Inputs(**vars(arguments)), settings)
    except ConfigurationError as error:
        print(f"[ERROR] {error}")
        return 2
    except ValidationError:
        print("[ERROR] The pipeline inputs or project settings are invalid.")
        return 2
    except OSError:
        print("[ERROR] The pipeline could not create or write its private execution report.")
        return 1
    for stage in manifest.stages:
        reason = f" ({stage.reason})" if stage.reason else ""
        print(f"[{stage.status.upper()}] {stage.name}{reason}")
    print(f"Execution {manifest.execution_id} {manifest.outcome}.")
    print(
        f"Manifest {manifest.inputs.output_dir / manifest.execution_id / 'execution_manifest.json'}"
    )
    return {"succeeded": 0, "failed": 1, "blocked": 3}[manifest.outcome]


if __name__ == "__main__":
    raise SystemExit(main())
