"""Offline tests for MongoDB settings, ownership checks and operations."""

from contextlib import contextmanager
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError, OperationFailure, ServerSelectionTimeoutError
from pytest import MonkeyPatch

from tcg_intelligence.config import Settings
from tcg_intelligence.storage import local_mongodb, mongodb
from tcg_intelligence.storage.mongodb import DatabaseCheckError


def test_default_mongodb_settings() -> None:
    settings = Settings(_env_file=None)
    assert settings.mongodb_uri.get_secret_value() == "mongodb://127.0.0.1:27018/"
    assert settings.mongodb_database == "tcg_intelligence"
    assert settings.mongodb_app_name == "tcg-intelligence"
    assert settings.mongodb_connect_timeout_ms == 5000
    assert settings.mongodb_server_selection_timeout_ms == 5000


def test_environment_overrides_dotenv_and_accepts_atlas_uri(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    env_file = tmp_path / "settings.env"
    env_file.write_text(
        "MONGODB_DATABASE=from_file\nMONGODB_CONNECT_TIMEOUT_MS=900\n", encoding="utf-8"
    )
    uri = "mongodb+srv://example_user:example_password@cluster.example.invalid/"
    monkeypatch.setenv("MONGODB_URI", uri)
    monkeypatch.setenv("MONGODB_DATABASE", "from_env")
    monkeypatch.setenv("MONGODB_APP_NAME", "test-app")
    monkeypatch.setenv("MONGODB_SERVER_SELECTION_TIMEOUT_MS", "1234")
    settings = Settings(_env_file=env_file)
    assert settings.mongodb_uri.get_secret_value() == uri
    assert settings.mongodb_database == "from_env"
    assert settings.mongodb_app_name == "test-app"
    assert settings.mongodb_connect_timeout_ms == 900
    assert settings.mongodb_server_selection_timeout_ms == 1234
    assert "example_password" not in repr(settings)
    assert "example_password" not in settings.model_dump_json()


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MONGODB_DATABASE", "with spaces"),
        ("MONGODB_DATABASE", "invalid/name"),
        ("MONGODB_DATABASE", "a" * 64),
        ("MONGODB_CONNECT_TIMEOUT_MS", "-1"),
        ("MONGODB_SERVER_SELECTION_TIMEOUT_MS", "0"),
        ("MONGODB_URI", "https://example_user:example_password@example.invalid"),
    ],
)
def test_invalid_settings_have_safe_errors(monkeypatch: MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None)
    assert "example_password" not in str(error.value)
    assert "configuration" in mongodb.safe_diagnostic(error.value)


def test_client_lifecycle_and_ping(monkeypatch: MonkeyPatch) -> None:
    factory = MagicMock()
    monkeypatch.setattr(mongodb, "MongoClient", factory)
    factory.assert_not_called()
    with (
        pytest.raises(RuntimeError, match="Synthetic failure"),
        mongodb.open_database(Settings(_env_file=None)) as database,
    ):
        database.client.admin.command.return_value = {"ok": 1}
        mongodb.ping_database(database)
        database.client.admin.command.assert_called_once_with("ping")
        raise RuntimeError("Synthetic failure")
    factory.assert_called_once_with(
        "mongodb://127.0.0.1:27018/",
        appname="tcg-intelligence",
        connectTimeoutMS=5000,
        serverSelectionTimeoutMS=5000,
        connect=False,
    )
    factory.return_value.__exit__.assert_called_once()


def test_ping_failure_and_credential_safe_categories() -> None:
    database = MagicMock()
    database.client.admin.command.return_value = {"ok": 0}
    with pytest.raises(DatabaseCheckError, match="ping"):
        mongodb.ping_database(database)
    for error, category in (
        (ServerSelectionTimeoutError("secret connection URI"), "timed out"),
        (OperationFailure("secret credential", code=18), "authentication"),
    ):
        diagnostic = mongodb.safe_diagnostic(error)
        assert category in diagnostic
        assert "secret" not in diagnostic


@pytest.mark.parametrize(
    ("uri", "database"),
    [
        ("mongodb+srv://cluster.example.invalid/", "tcg_intelligence"),
        ("mongodb://127.0.0.1:27018/", "another_project"),
        ("mongodb://127.0.0.1:27018/?directConnection=true", "tcg_intelligence"),
        ("mongodb://127.0.0.1:99999/", "tcg_intelligence"),
    ],
)
def test_rejects_unexpected_settings_before_contacting_docker(
    monkeypatch: MonkeyPatch,
    uri: str,
    database: str,
) -> None:
    monkeypatch.setenv("MONGODB_URI", uri)
    monkeypatch.setenv("MONGODB_DATABASE", database)
    docker = MagicMock()
    monkeypatch.setattr(local_mongodb, "_docker", docker)
    with (
        pytest.raises(DatabaseCheckError, match="local Compose URI"),
        local_mongodb.open_verified_local_database(Settings(_env_file=None)),
    ):
        pytest.fail("Unsafe target was accepted")
    docker.assert_not_called()


def test_requires_compose_labels_volume_and_process_identity(monkeypatch: MonkeyPatch) -> None:
    container = "a" * 64
    process = "b" * 24
    metadata = (
        f"{container}|tcg-intelligence|mongodb|healthy|"
        '[{"HostIp":"127.0.0.1","HostPort":"27018"}]|volume:tcg_mongodb_data'
    )
    docker = MagicMock(
        side_effect=[
            metadata.replace("tcg-intelligence", "another-project"),
            metadata,
            "tcg-intelligence|mongodb_data",
            process,
            metadata,
            "tcg-intelligence|mongodb_data",
            process,
        ],
    )
    monkeypatch.setattr(local_mongodb, "_docker", docker)
    database = MagicMock()
    database.client.admin.command.side_effect = [
        {"ok": 1},
        {"topologyVersion": {"processId": "c" * 24}},
        {"ok": 1},
        {"topologyVersion": {"processId": process}},
    ]

    @contextmanager
    def open_test_database(settings):
        yield database

    monkeypatch.setattr(local_mongodb, "open_database", open_test_database)
    settings = Settings(_env_file=None)
    with (
        pytest.raises(DatabaseCheckError, match="ownership"),
        local_mongodb.open_verified_local_database(settings),
    ):
        pytest.fail("Unowned target was accepted")
    with (
        pytest.raises(DatabaseCheckError, match="not the verified"),
        local_mongodb.open_verified_local_database(settings),
    ):
        pytest.fail("Different server process was accepted")
    with local_mongodb.open_verified_local_database(settings) as verified:
        assert verified is database


def test_metadata_is_idempotent_and_conflicts_are_preserved() -> None:
    database = MagicMock()
    collection = database.__getitem__.return_value
    documents = {}

    def upsert(query, update, **options):
        assert options["upsert"]
        return documents.setdefault(query["_id"], {**query, **update["$setOnInsert"]})

    collection.find_one_and_update.side_effect = upsert
    collection.find_one.side_effect = lambda query: documents.get(query["_id"])
    assert local_mongodb.initialization_status(database) == "not initialized"
    local_mongodb.initialize_metadata(database)
    initial = documents["project"].copy()
    local_mongodb.initialize_metadata(database)
    assert documents["project"] == initial
    assert local_mongodb.initialization_status(database) == "initialized"
    documents["project"]["schema_version"] = 99
    with pytest.raises(DatabaseCheckError, match="conflicts"):
        local_mongodb.initialize_metadata(database)
    assert documents["project"]["schema_version"] == 99


def test_smoke_test_cleans_up_only_owned_document_on_failure() -> None:
    database = MagicMock()
    collection = database.__getitem__.return_value
    collection.find_one.return_value = None
    collection.delete_one.return_value.deleted_count = 1
    with pytest.raises(DatabaseCheckError, match="could not be verified after insert"):
        local_mongodb.run_smoke_test(database)
    document = collection.insert_one.call_args.args[0]
    collection.delete_one.assert_called_once_with(
        {field: document[field] for field in ("_id", "run_id", "project")}
    )
    collection.update_one.assert_not_called()


def test_smoke_test_does_not_remove_existing_document_after_id_collision() -> None:
    database = MagicMock()
    collection = database.__getitem__.return_value
    collection.insert_one.side_effect = DuplicateKeyError("Synthetic collision")
    with pytest.raises(DatabaseCheckError, match="already exists"):
        local_mongodb.run_smoke_test(database)
    collection.delete_one.assert_not_called()
