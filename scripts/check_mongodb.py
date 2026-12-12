"""Run an explicit CRUD smoke test against the verified local Compose database."""

from pydantic import ValidationError
from pymongo.errors import PyMongoError

from tcg_intelligence.config import Settings
from tcg_intelligence.storage.local_mongodb import (
    DATABASE,
    TEST_COLLECTION,
    open_verified_local_database,
    run_smoke_test,
)
from tcg_intelligence.storage.mongodb import DatabaseCheckError, safe_diagnostic


def main() -> int:
    """Verify local MongoDB CRUD and leave one document for Compass inspection."""
    try:
        with open_verified_local_database(Settings()) as database:
            print("[PASS] MongoDB connection established.")
            run_id = run_smoke_test(database)
    except (DatabaseCheckError, PyMongoError, ValidationError, ValueError) as error:
        print(f"[ERROR] {safe_diagnostic(error)}")
        return 1
    print("[PASS] Temporary document inserted.")
    print("[PASS] Temporary document retrieved.")
    print("[PASS] Temporary document updated and verified.")
    print("[PASS] Temporary document deleted.")
    print("[PASS] Persistent verification document saved.")
    print(f"[INFO] Database: {DATABASE}")
    print(f"[INFO] Collection: {TEST_COLLECTION}")
    print(f"[INFO] Verification run: {run_id}")
    print("[SUCCESS] All MongoDB smoke tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
