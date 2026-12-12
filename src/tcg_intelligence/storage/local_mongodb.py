"""Project-owned Compose verification and development-only database operations."""

import json
import re
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from tcg_intelligence.config import Settings
from tcg_intelligence.storage.mongodb import (
    DatabaseCheckError,
    MongoDatabase,
    open_database,
    ping_database,
)

PROJECT = "tcg-intelligence"
DATABASE = "tcg_intelligence"
METADATA_COLLECTION = "project_metadata"
TEST_COLLECTION = "_connection_test"
VERIFICATION_ID = "mongodb_connectivity_verified"
_METADATA = {"project_name": PROJECT, "schema_version": 1, "storage_backend": "mongodb"}


def _docker(*args: str) -> str:
    try:
        return subprocess.run(
            ["docker", *args], check=True, capture_output=True, encoding="utf-8", timeout=15
        ).stdout.strip()
    except (OSError, UnicodeError, subprocess.SubprocessError):
        raise DatabaseCheckError(
            "Could not verify the project-owned MongoDB service in Docker."
        ) from None


def _compose_process_id(port: str) -> str:
    container_format = (
        '{{.Id}}|{{index .Config.Labels "com.docker.compose.project"}}|'
        '{{index .Config.Labels "com.docker.compose.service"}}|{{.State.Health.Status}}|'
        '{{json (index .NetworkSettings.Ports "27017/tcp")}}|'
        '{{range .Mounts}}{{if eq .Destination "/data/db"}}{{.Type}}:{{.Name}}{{end}}{{end}}'
    )
    metadata = _docker("container", "inspect", "tcg-mongodb", "--format", container_format)
    container_id, *details = metadata.split("|")
    expected_binding = [{"HostIp": "127.0.0.1", "HostPort": port}]
    if (
        not re.fullmatch(r"[0-9a-f]{64}", container_id)
        or len(details) != 5
        or details[:3] != [PROJECT, "mongodb", "healthy"]
        or json.loads(details[3]) != expected_binding
        or details[4] != "volume:tcg_mongodb_data"
    ):
        raise DatabaseCheckError(
            "MongoDB container ownership, health, port or volume did not match."
        )

    volume_format = (
        '{{index .Labels "com.docker.compose.project"}}|'
        '{{index .Labels "com.docker.compose.volume"}}'
    )
    if _docker("volume", "inspect", "tcg_mongodb_data", "--format", volume_format) != (
        f"{PROJECT}|mongodb_data"
    ):
        raise DatabaseCheckError("MongoDB volume does not belong to this Compose project.")

    process_id = _docker(
        "exec",
        container_id,
        "mongosh",
        "--quiet",
        "--norc",
        "--eval",
        "print(db.adminCommand({hello: 1}).topologyVersion.processId.toHexString())",
    )
    if not re.fullmatch(r"[0-9a-f]{24}", process_id):
        raise DatabaseCheckError("Could not verify the MongoDB server process identity.")
    return process_id


@contextmanager
def open_verified_local_database(settings: Settings) -> Iterator[MongoDatabase]:
    """Allow development writes only to the project-owned Docker MongoDB."""
    local_uri = re.fullmatch(
        r"mongodb://127\.0\.0\.1:([1-9][0-9]{0,4})/?", settings.mongodb_uri.get_secret_value()
    )
    if settings.mongodb_database != DATABASE or local_uri is None or int(local_uri[1]) > 65535:
        raise DatabaseCheckError(
            "Writes require the local Compose URI and tcg_intelligence database."
        )
    process_id = _compose_process_id(local_uri[1])
    with open_database(settings) as database:
        ping_database(database)
        reply = database.client.admin.command("hello")
        if str(reply.get("topologyVersion", {}).get("processId")) != process_id:
            raise DatabaseCheckError(
                "The configured endpoint is not the verified Docker MongoDB server."
            )
        yield database


def initialize_metadata(database: MongoDatabase) -> None:
    """Insert stable metadata if absent and reject existing conflicts."""
    document = database[METADATA_COLLECTION].find_one_and_update(
        {"_id": "project"},
        {"$setOnInsert": {**_METADATA, "created_at": datetime.now(UTC)}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    if not _matches_metadata(document):
        raise DatabaseCheckError("Existing project metadata conflicts with the expected values.")


def _matches_metadata(document: dict[str, Any] | None) -> bool:
    return document is not None and all(
        document.get(key) == value for key, value in _METADATA.items()
    )


def initialization_status(database: MongoDatabase) -> str:
    """Read whether compatible initialization metadata exists."""
    document = database[METADATA_COLLECTION].find_one({"_id": "project"})
    if document is None:
        return "not initialized"
    return "initialized" if _matches_metadata(document) else "conflicting metadata"


def run_smoke_test(database: MongoDatabase) -> str:
    """Verify CRUD and refresh a single persistent verification document."""
    collection = database[TEST_COLLECTION]
    run_id = uuid4().hex
    selector = {"_id": f"temporary-{run_id}", "run_id": run_id, "project": PROJECT}
    inserted = False
    try:
        try:
            collection.insert_one({**selector, "status": "inserted"})
        except DuplicateKeyError:
            raise DatabaseCheckError("Temporary smoke-test identifier already exists.") from None
        inserted = True
        if collection.find_one(selector) != {**selector, "status": "inserted"}:
            raise DatabaseCheckError(
                "Temporary smoke-test document could not be verified after insert."
            )
        result = collection.update_one(selector, {"$set": {"status": "updated"}})
        if result.modified_count != 1 or collection.find_one(selector) != {
            **selector,
            "status": "updated",
        }:
            raise DatabaseCheckError(
                "Temporary smoke-test document could not be verified after update."
            )
    finally:
        if inserted:
            removed = collection.delete_one(selector)
            if (
                removed.deleted_count != 1
                or collection.find_one({"_id": selector["_id"]}) is not None
            ):
                raise DatabaseCheckError(
                    "Temporary smoke-test document could not be verified after deletion."
                )

    verification = {"_id": VERIFICATION_ID, "project": PROJECT, "source": "mongodb_smoke_test"}
    try:
        collection.update_one(
            verification,
            {"$set": {"status": "verified", "verified_at": datetime.now(UTC), "run_id": run_id}},
            upsert=True,
        )
    except DuplicateKeyError:
        raise DatabaseCheckError(
            "The persistent verification identifier is owned by another document."
        ) from None
    if collection.find_one({**verification, "run_id": run_id, "status": "verified"}) is None:
        raise DatabaseCheckError("The persistent verification document could not be verified.")
    return run_id
