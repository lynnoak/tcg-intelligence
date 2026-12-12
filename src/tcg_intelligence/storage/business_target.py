"""Verify the project-owned local target for all business storage entry points."""

import re
from collections.abc import Iterator
from contextlib import contextmanager

from tcg_intelligence.config import Settings

from .local_mongodb import initialization_status, open_verified_local_database
from .mongodb import DatabaseCheckError, MongoDatabase


@contextmanager
def open_business_database(settings: Settings) -> Iterator[MongoDatabase]:
    """Verify Docker process identity and initialized project ownership."""
    with open_verified_local_database(settings) as database:
        if initialization_status(database) != "initialized":
            raise DatabaseCheckError(
                "The dedicated database lacks compatible project ownership metadata."
            )
        yield database


def new_synthetic_database(main: MongoDatabase, name: str) -> MongoDatabase:
    """Reserve a clean validation database on the already verified local server."""
    if main.name != "tcg_intelligence" or not re.fullmatch(
        r"tcg_intelligence_ingestion_test_[0-9a-f]{8}",
        name,
    ):
        raise DatabaseCheckError(
            "The synthetic database name is outside the approved local namespace."
        )
    if initialization_status(main) != "initialized":
        raise DatabaseCheckError("The primary database ownership marker was not verified.")
    database = main.client[name]
    if database.list_collection_names():
        raise DatabaseCheckError("The synthetic database already contains resources.")
    database.project_metadata.insert_one(
        {
            "_id": "test-owner",
            "project_name": "tcg-intelligence",
            "purpose": "synthetic-ingestion-validation",
        }
    )
    return database
