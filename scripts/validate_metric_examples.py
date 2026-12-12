"""Validate hand-checked synthetic metric contracts with optional guarded MongoDB integration."""

import argparse

from pymongo.errors import PyMongoError

from tcg_intelligence.metrics.examples import EXPECTED, python_reference
from tcg_intelligence.metrics.registry import OUTPUT, write_json
from tcg_intelligence.metrics.synthetic_validation import validate_mongodb
from tcg_intelligence.storage.mongodb import DatabaseCheckError, safe_diagnostic


def main() -> int:
    """Write independent synthetic results and optional results from an isolated database."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mongodb", action="store_true", help="Write fixtures to a fresh synthetic database"
    )
    options = parser.parse_args()
    try:
        actual = python_reference()
        if actual != EXPECTED:
            raise ValueError("Python reference results differ from the hand-checked oracle.")
        results = {"context": "synthetic only", "expected": EXPECTED, "python": actual}
        path = OUTPUT / "synthetic_reference.json"
        write_json(path, results)
        if options.mongodb:
            results["mongodb"] = validate_mongodb()
            path = OUTPUT / "synthetic_mongodb.json"
            write_json(path, results)
    except (DatabaseCheckError, PyMongoError) as error:
        print(f"[ERROR] {safe_diagnostic(error)}")
        return 1
    except (ValueError, OSError) as error:
        print(f"[ERROR] Synthetic metric validation failed: {error}")
        return 1
    print(f"Matched {len(EXPECTED)} synthetic expected results in {path}.")
    if options.mongodb:
        print(f"Validated isolated database {results['mongodb']['database']}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
