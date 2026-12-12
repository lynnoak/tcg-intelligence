"""Initialize and verify the dedicated MongoDB business schema."""

import json

from pydantic import ValidationError
from pymongo.errors import PyMongoError

from tcg_intelligence.config import Settings
from tcg_intelligence.storage.business_target import open_business_database
from tcg_intelligence.storage.collections import initialize_schema
from tcg_intelligence.storage.mongodb import DatabaseCheckError, safe_diagnostic


def main() -> int:
    """Create missing business collection definitions on the verified local target."""
    try:
        with open_business_database(Settings()) as database:
            print(json.dumps(initialize_schema(database), sort_keys=True))
    except (DatabaseCheckError, PyMongoError, ValidationError, ValueError) as error:
        print(f"[ERROR] {safe_diagnostic(error)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
