"""Initialize project metadata in the verified local Compose database."""

from pydantic import ValidationError
from pymongo.errors import PyMongoError

from tcg_intelligence.config import Settings
from tcg_intelligence.storage.local_mongodb import initialize_metadata, open_verified_local_database
from tcg_intelligence.storage.mongodb import DatabaseCheckError, safe_diagnostic


def main() -> int:
    """Initialize project metadata and report a safe diagnostic on failure."""
    try:
        with open_verified_local_database(Settings()) as database:
            initialize_metadata(database)
    except (DatabaseCheckError, PyMongoError, ValidationError, ValueError) as error:
        print(f"[ERROR] {safe_diagnostic(error)}")
        return 1
    print("[PASS] Project metadata is initialized.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
