"""Reconcile canonical KPI definitions and generate the machine-readable registry."""

import argparse

from tcg_intelligence.metrics.registry import OUTPUT, build_registry, write_json


def main() -> int:
    """Validate the canonical catalog and write the generated registry."""
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        registry, _ = build_registry()
        write_json(OUTPUT / "registry.json", registry.model_dump(mode="json"))
    except (ValueError, KeyError, OSError) as error:
        print(f"[ERROR] Registry generation failed: {error}")
        return 1
    print(f"Validated {len(registry.metrics)} canonical KPIs in {OUTPUT / 'registry.json'}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
