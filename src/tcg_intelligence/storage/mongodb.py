"""MongoDB connections and credential-safe diagnostics."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from pydantic import ValidationError
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import ConfigurationError, ConnectionFailure, OperationFailure, PyMongoError

from tcg_intelligence.config import Settings

type MongoDatabase = Database[dict[str, Any]]


class DatabaseCheckError(RuntimeError):
    """A project-authored diagnostic safe to show to the developer."""


@contextmanager
def open_database(settings: Settings) -> Iterator[MongoDatabase]:
    """Create one lazy client for the operation and close it on exit."""
    with MongoClient(
        settings.mongodb_uri.get_secret_value(),
        appname=settings.mongodb_app_name,
        connectTimeoutMS=settings.mongodb_connect_timeout_ms,
        serverSelectionTimeoutMS=settings.mongodb_server_selection_timeout_ms,
        connect=False,
    ) as client:
        yield client[settings.mongodb_database]


def ping_database(database: MongoDatabase) -> None:
    """Explicitly verify connectivity using MongoDB's ping command."""
    if database.client.admin.command("ping").get("ok") != 1:
        raise DatabaseCheckError("MongoDB ping did not return success.")


def safe_diagnostic(error: Exception) -> str:
    """Classify failures without echoing connection strings or server messages."""
    if isinstance(error, DatabaseCheckError):
        return str(error)
    if isinstance(error, OperationFailure) and error.code in {13, 18}:
        return "MongoDB authentication or authorization failed."
    if isinstance(error, PyMongoError) and error.timeout:
        return "MongoDB connection or operation timed out."
    if isinstance(error, ConnectionFailure):
        return "MongoDB connection failed."
    if isinstance(error, (ConfigurationError, ValidationError, ValueError)):
        return "MongoDB configuration is invalid. Check the connection settings."
    return "MongoDB operation failed."
