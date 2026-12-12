"""MongoDB BSON validators and explicit query indexes for the business schema."""

from copy import deepcopy
from dataclasses import dataclass

from pydantic import BaseModel

from tcg_intelligence.models import Tournament
from tcg_intelligence.models.common import SourceEvidence

from .artifact_reader import ENTITY_MODELS, STORAGE_VERSION, Document
from .mongodb import DatabaseCheckError, MongoDatabase

STRING = {"bsonType": "string"}
DATE = {"bsonType": "date"}
INTEGER = {"bsonType": ["int", "long"], "minimum": 0}
VERSION = {**INTEGER, "enum": [STORAGE_VERSION]}
OPERATIONAL_COLLECTIONS = ("ingestion_runs", "tournament_observations")


def _object(properties: Document, optional: tuple[str, ...] = ()) -> Document:
    return {
        "bsonType": "object",
        "properties": properties,
        "additionalProperties": False,
        "required": sorted(properties.keys() - set(optional)),
    }


def bson_schema(model: type[BaseModel]) -> Document:
    """Translate the supported subset of strict model schemas into native BSON shapes."""
    root = model.model_json_schema(mode="serialization", by_alias=True)
    definitions = root.get("$defs", {})

    def convert(node: Document) -> Document:
        if "$ref" in node:
            return convert(definitions[node["$ref"].removeprefix("#/$defs/")])
        supported = {
            "$defs",
            "title",
            "description",
            "default",
            "type",
            "format",
            "properties",
            "required",
            "additionalProperties",
            "items",
            "anyOf",
            "const",
            "enum",
            "minimum",
            "maximum",
            "exclusiveMinimum",
            "exclusiveMaximum",
            "minLength",
            "maxLength",
            "minItems",
            "maxItems",
            "pattern",
        }
        if node.keys() - supported:
            raise ValueError("The entity schema contains unsupported BSON translation keywords.")
        if "anyOf" in node:
            return {"anyOf": [convert(item) for item in node["anyOf"]]}
        kind = node.get("type")
        kind = {
            "integer": ["int", "long"],
            "boolean": "bool",
            "number": ["double", "decimal"],
        }.get(kind, kind)
        if node.get("format") == "date-time":
            kind = "date"
        result = {"bsonType": kind} if kind else {}
        for key in (
            "additionalProperties",
            "minimum",
            "maximum",
            "minLength",
            "maxLength",
            "minItems",
            "maxItems",
            "pattern",
            "enum",
        ):
            if key in node:
                result[key] = node[key]
        if "exclusiveMinimum" in node:
            result.update(minimum=node["exclusiveMinimum"], exclusiveMinimum=True)
        if "exclusiveMaximum" in node:
            result.update(maximum=node["exclusiveMaximum"], exclusiveMaximum=True)
        if "const" in node:
            result["enum"] = [node["const"]]
        if "properties" in node:
            result["properties"] = {
                name: convert(schema) for name, schema in node["properties"].items()
            }
        if "required" in node:
            result["required"] = sorted(node["required"])
        if "items" in node:
            result["items"] = convert(node["items"])
        return result

    return convert(root)


@dataclass(frozen=True, slots=True)
class Index:
    name: str
    fields: tuple[tuple[str, int], ...]
    unique: bool = False


def _index(name: str, *fields: str, unique: bool = False) -> Index:
    return Index(name, tuple((field, 1) for field in fields), unique)


INDEXES = {
    "tournaments": (
        _index("source_tournament", "provider", "game", "source_tournament_id", unique=True),
        _index("game_format_schedule", "game", "format_id", "scheduled_start_at"),
    ),
    "standings": (
        _index("group_placement", "observation_group_id", "placement"),
        _index("group_archetype", "observation_group_id", "archetype.source_archetype_id"),
    ),
    "decks": (
        _index("standing_deck", "standing_id"),
        _index("group_decks", "observation_group_id"),
    ),
    "deck_cards": (
        _index("deck_category_ordinal", "deck_id", "category", "ordinal", unique=True),
        _index("printing_batch", "source_printing_id", "ingestion_batch_id"),
        _index("group_set", "observation_group_id", "set_code"),
    ),
    "source_card_printings": (
        _index("source_printing", "provider", "game", "set_code", "collector_number", unique=True),
    ),
    "tournament_observations": (
        Index("tournament_observation_order", (("tournament_id", 1), ("observed_at", -1))),
        _index("observations_by_batch", "ingestion_batch_id"),
        _index("observations_by_acquisition", "acquisition_run_id"),
    ),
    "ingestion_runs": (
        _index("ingestion_by_acquisition", "acquisition_run_id", "normalization_version"),
        _index("ingestion_by_status", "status", "started_at"),
    ),
}


def collection_schemas() -> dict[str, Document]:
    """Define BSON validation for seven collections without touching MongoDB."""
    schemas = {}
    for name, model in ENTITY_MODELS.items():
        schema = bson_schema(model)
        schema["properties"].update(
            created_at=DATE, updated_at=DATE, storage_schema_version=VERSION
        )
        schema["properties"]["disposition"]["enum"] = ["accepted", "accepted_with_warnings"]
        schema["required"].extend(("created_at", "updated_at", "storage_schema_version"))
        if name in {"tournaments", "source_card_printings"}:
            schema["properties"].update(
                projection_batch_id=STRING,
                projection_state={
                    **STRING,
                    "enum": ["staged", "published"],
                },
            )
            schema["required"].extend(("projection_batch_id", "projection_state"))
        else:
            schema["properties"]["ingestion_batch_id"] = STRING
            schema["required"].append("ingestion_batch_id")
        schemas[name] = schema
    counts = _object(dict.fromkeys(ENTITY_MODELS, INTEGER))
    timestamps = {"created_at": DATE, "updated_at": DATE, "storage_schema_version": VERSION}
    schemas["tournament_observations"] = _object(
        {
            "_id": STRING,
            **timestamps,
            "tournament_id": STRING,
            "provider": STRING,
            "game": STRING,
            "acquisition_run_id": STRING,
            "ingestion_batch_id": STRING,
            "observed_at": DATE,
            "expected_standings": INTEGER,
            "expected_decks": INTEGER,
            "expected_card_entries": INTEGER,
            "completion_status": {"enum": ["unknown", "completed", "ongoing", "cancelled"]},
            "verification_status": {"enum": ["staged", "verified"]},
            "tournament": bson_schema(Tournament),
            "evidence": _object(
                dict.fromkeys(("listing", "detail", "standings"), bson_schema(SourceEvidence))
            ),
        }
    )
    attempt = _object(
        {
            "normalization_execution_id": STRING,
            "manifest_sha256": STRING,
            "source_manifest_sha256": STRING,
            "artifact_hashes": {"bsonType": "object"},
            "started_at": STRING,
            "attempt_id": STRING,
            "executed_at": DATE,
        }
    )
    schemas["ingestion_runs"] = {
        "oneOf": [
            _object(
                {
                    "_id": STRING,
                    **timestamps,
                    "provider": STRING,
                    "acquisition_run_id": STRING,
                    "normalization_version": STRING,
                    "entity_schema_version": INTEGER,
                    "status": {"enum": ["loading", "validating", "succeeded", "failed"]},
                    "attempt_count": INTEGER,
                    "attempts": {"bsonType": "array", "maxItems": 5, "items": attempt},
                    "expected_counts": counts,
                    "inserted_counts": counts,
                    "matched_counts": counts,
                    "modified_counts": counts,
                    "verified_counts": counts,
                    "excluded_count": INTEGER,
                    "validation_failure_count": INTEGER,
                    "started_at": DATE,
                    "completed_at": DATE,
                    "last_error": STRING,
                    "projection_status": {"enum": ["pending", "current"]},
                },
                ("completed_at", "last_error"),
            ),
            _object({"_id": {"enum": ["loader-lock"]}, "owner": STRING, "created_at": DATE}),
        ]
    }
    return deepcopy(schemas)


def inspect_schema(database: MongoDatabase, *, require_complete: bool = True) -> Document:
    """Check all approved existing definitions and report missing resources."""
    schemas = collection_schemas()
    existing = {
        item["name"]: item.get("options", {})
        for item in database.list_collections(filter={"name": {"$in": list(schemas)}})
    }
    missing_collections = []
    missing_indexes = {}
    for name, expected in schemas.items():
        options = existing.get(name)
        if options is None:
            missing_collections.append(name)
            missing_indexes[name] = list(INDEXES[name])
            continue
        if (
            options.get("validator") != {"$jsonSchema": expected}
            or options.get("validationLevel", "strict") != "strict"
            or options.get("validationAction", "error") != "error"
            or options.get("collation", {}).get("locale", "simple") != "simple"
        ):
            raise DatabaseCheckError(f"Incompatible BSON validation or collation on {name}.")
        actual = {index["name"]: index for index in database[name].list_indexes()}
        if actual.keys() - {"_id_", *(index.name for index in INDEXES[name])}:
            raise DatabaseCheckError(f"Unapproved existing index on {name}.")
        missing_indexes[name] = []
        for index in INDEXES[name]:
            spec = actual.get(index.name)
            if spec is None:
                missing_indexes[name].append(index)
            elif (
                tuple(spec["key"].items()) != index.fields
                or spec.get("unique", False) != index.unique
                or (spec.keys() - {"name", "key", "v", "unique", "ns"})
            ):
                raise DatabaseCheckError(f"Incompatible index {index.name} on {name}.")
    if require_complete and (missing_collections or any(missing_indexes.values())):
        raise DatabaseCheckError("The approved business schema is incomplete.")
    return {"missing_collections": missing_collections, "missing_indexes": missing_indexes}


def initialize_schema(database: MongoDatabase) -> Document:
    """Add only missing definitions after auditing all existing collections."""
    missing = inspect_schema(database, require_complete=False)
    schemas = collection_schemas()
    for name in missing["missing_collections"]:
        database.create_collection(
            name,
            validator={"$jsonSchema": schemas[name]},
            validationLevel="strict",
            validationAction="error",
        )
    for name, indexes in missing["missing_indexes"].items():
        for index in indexes:
            database[name].create_index(list(index.fields), name=index.name, unique=index.unique)
    inspect_schema(database)
    return {
        "created_collections": missing["missing_collections"],
        "created_indexes": sum(map(len, missing["missing_indexes"].values())),
        "verified_collections": len(schemas),
        "verified_indexes": sum(map(len, INDEXES.values())),
    }
