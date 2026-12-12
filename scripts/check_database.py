"""Check MongoDB connectivity and initialization without writing data."""

import pymongo
from pydantic import ValidationError
from pymongo.errors import OperationFailure, PyMongoError

from tcg_intelligence.config import Settings
from tcg_intelligence.storage.local_mongodb import initialization_status
from tcg_intelligence.storage.mongodb import (
    DatabaseCheckError,
    open_database,
    ping_database,
    safe_diagnostic,
)


def main() -> int:
    """Report connectivity and distinguish it from initialization."""
    print(f"[INFO] PyMongo: {pymongo.version}")
    try:
        settings = Settings()
        print(f"[INFO] Database: {settings.mongodb_database}")
        with open_database(settings) as database:
            ping_database(database)
            print("[PASS] MongoDB connection established.")
            try:
                version = database.client.server_info()["version"]
            except OperationFailure as error:
                if error.code not in {13, 18}:
                    raise
                version = "unavailable with current permissions"
            print(f"[INFO] MongoDB server: {version}")
            print(f"[INFO] Project initialization: {initialization_status(database)}")
    except (DatabaseCheckError, PyMongoError, ValidationError, ValueError) as error:
        print(f"[ERROR] {safe_diagnostic(error)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
