"""Generate per-KPI readiness and dependencies from reviewed H1 aggregate evidence."""

import argparse

from tcg_intelligence.metrics.registry import OUTPUT, build_registry, summarize, write_reports


def main() -> int:
    """Validate and report gaps for the explicitly selected evidence context."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-context", required=True, choices=["h1"])
    parser.parse_args()
    try:
        registry, evidence = build_registry()
        write_reports(registry, evidence)
    except (ValueError, KeyError, OSError) as error:
        print(f"[ERROR] Gap analysis failed: {error}")
        return 1
    print(f"Wrote {len(registry.metrics)} H1 assessments to {OUTPUT}.")
    print(f"H1 computation blockers by metric: {summarize(registry)['h1_blocker_counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
