"""Guarded bulk loading, coherent publication and full read-back verification."""

from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from itertools import batched
from uuid import uuid4

from bson import BSON
from bson.codec_options import CodecOptions
from pymongo import UpdateOne
from pymongo.errors import BulkWriteError, DuplicateKeyError

from tcg_intelligence.models.common import NORMALIZATION_VERSION, SCHEMA_VERSION
from tcg_intelligence.validation.portfolio import PORTFOLIO_BATCH_PREFIX

from .artifact_reader import ENTITY_MODELS, STORAGE_VERSION, ArtifactBatch, Document
from .collections import inspect_schema
from .mongodb import DatabaseCheckError, MongoDatabase, safe_diagnostic

BATCH_SIZE = 500
IMMUTABLE = ("standings", "decks", "deck_cards")
_CODEC = CodecOptions(tz_aware=True, tzinfo=UTC)
_ZERO = dict.fromkeys(ENTITY_MODELS, 0)


def _bson(document: Document) -> Document:
    """Use actual BSON precision and UTC when comparing storage payloads."""
    return BSON.encode(document).decode(_CODEC)


def _stable(document: Document, *ignore: str) -> Document:
    value = {
        key: item
        for key, item in document.items()
        if key
        not in {
            "created_at",
            "updated_at",
            *ignore,
        }
    }
    if "processing" in value:
        value["processing"] = {
            key: item for key, item in value["processing"].items() if key != "processed_at"
        }
    if "tournament" in value:
        value["tournament"] = _stable(value["tournament"])
    return _bson(value)


def _stamp(value: Document, now: datetime) -> Document:
    return {
        **value,
        "created_at": now,
        "updated_at": now,
        "storage_schema_version": STORAGE_VERSION,
    }


def _observations(artifact: ArtifactBatch) -> list[Document]:
    tournaments = {row.id: row for row in artifact.batch.tournaments}
    sizes = {
        name: Counter(item.observation_group_id for item in artifact.batch.collections()[name])
        for name in IMMUTABLE
    }
    return [
        {
            "_id": group.id,
            "tournament_id": group.tournament_id,
            "provider": group.detail.provider,
            "game": group.detail.game,
            "acquisition_run_id": artifact.acquisition_id,
            "ingestion_batch_id": artifact.batch_id,
            "observed_at": max(
                group.detail.acquired_at, group.standings.acquired_at, group.listing.acquired_at
            ),
            "expected_standings": sizes["standings"][group.id],
            "expected_decks": sizes["decks"][group.id],
            "expected_card_entries": sizes["deck_cards"][group.id],
            "completion_status": tournaments[group.tournament_id].completion_status,
            "verification_status": "staged",
            "tournament": tournaments[group.tournament_id].bson_document(),
            "evidence": {
                name: getattr(group, name).bson_document()
                for name in ("detail", "standings", "listing")
            },
        }
        for group in artifact.batch.groups
    ]


def _documents(artifact: ArtifactBatch, now: datetime) -> dict[str, list[Document]]:
    documents = {}
    for name, rows in artifact.batch.collections().items():
        metadata = (
            {"ingestion_batch_id": artifact.batch_id}
            if name in IMMUTABLE
            else {"projection_state": "staged", "projection_batch_id": artifact.batch_id}
        )
        documents[name] = [_stamp({**row.bson_document(), **metadata}, now) for row in rows]
    documents["tournament_observations"] = [_stamp(row, now) for row in _observations(artifact)]
    return documents


def _existing(database: MongoDatabase, name: str, identifiers: list[str]) -> dict[str, Document]:
    return {
        row["_id"]: row
        for group in batched(identifiers, BATCH_SIZE)
        for row in database[name].find({"_id": {"$in": list(group)}})
    }


def _assert_equal(expected: Document, found: Document, *ignore: str) -> None:
    if not isinstance(found.get("created_at"), datetime) or not isinstance(
        found.get("updated_at"), datetime
    ):
        raise DatabaseCheckError("Database-owned creation or update timestamp is missing.")
    if _stable(expected, *ignore) != _stable(found, *ignore):
        raise DatabaseCheckError("An existing entity has conflicting immutable content.")


def _verify_identity(name: str, expected: Document, found: Document, batch_id: str) -> None:
    if name in IMMUTABLE:
        _assert_equal(expected, found)
    elif name == "tournament_observations":
        _assert_equal(expected, found, "verification_status")
    elif found.get("projection_state") == "staged" and found.get("projection_batch_id") == batch_id:
        _assert_equal(expected, found)
    else:
        fields = (
            ("provider", "game", "source_tournament_id")
            if name == "tournaments"
            else ("provider", "game", "set_code", "collector_number")
        )
        if any(expected[key] != found.get(key) for key in fields):
            raise DatabaseCheckError(
                "An existing projection identifier has an incompatible source identity."
            )
        if not isinstance(found.get("created_at"), datetime) or not isinstance(
            found.get("updated_at"), datetime
        ):
            raise DatabaseCheckError("A projection is missing database-owned timestamps.")


def _preflight(database: MongoDatabase, docs: dict[str, list[Document]], batch_id: str) -> None:
    for name, values in docs.items():
        existing = _existing(database, name, [row["_id"] for row in values])
        for expected in values:
            found = existing.get(expected["_id"])
            if found:
                _verify_identity(name, expected, found, batch_id)
    for group in docs["tournament_observations"]:
        # Millisecond ties across different groups require a reviewed ordering decision.
        competitors = database.tournament_observations.find(
            {
                "tournament_id": group["tournament_id"],
                "observed_at": _bson(group)["observed_at"],
                "_id": {"$ne": group["_id"]},
                "verification_status": "verified",
            }
        )
        if any(
            database.ingestion_runs.find_one(
                {"_id": row["ingestion_batch_id"], "status": "succeeded"}
            )
            for row in competitors
            if row["ingestion_batch_id"].startswith(PORTFOLIO_BATCH_PREFIX)
            == batch_id.startswith(PORTFOLIO_BATCH_PREFIX)
        ):
            raise DatabaseCheckError(
                "Different published observations have the same ordering timestamp."
            )


def _bulk(database: MongoDatabase, name: str, documents: list[Document]) -> tuple[int, int, int]:
    """Upsert in ordered bounded chunks using acknowledged insert-if-absent writes."""
    inserted = matched = modified = 0
    for group in batched(documents, BATCH_SIZE):
        operations = [
            UpdateOne(
                {"_id": value["_id"]},
                {"$setOnInsert": {key: item for key, item in value.items() if key != "_id"}},
                upsert=True,
            )
            for value in group
        ]
        try:
            result = database[name].bulk_write(operations, ordered=True)
        except BulkWriteError as error:
            details = error.details or {}
            raise _BulkFailure(
                (
                    inserted + details.get("nUpserted", 0),
                    matched + details.get("nMatched", 0),
                    modified + details.get("nModified", 0),
                )
            ) from None
        if not result.acknowledged:
            raise DatabaseCheckError("MongoDB did not acknowledge a business write.")
        inserted += result.upserted_count
        matched += result.matched_count
        modified += result.modified_count
    return inserted, matched, modified


class _BulkFailure(DatabaseCheckError):
    def __init__(self, counts: tuple[int, int, int]) -> None:
        super().__init__(
            "An ordered MongoDB bulk write failed. Acknowledged progress was recorded."
        )
        self.counts = counts


@contextmanager
def _loader_lock(database: MongoDatabase) -> Iterator[None]:
    owner = uuid4().hex
    try:
        database.ingestion_runs.insert_one(
            {
                "_id": "loader-lock",
                "owner": owner,
                "created_at": datetime.now(UTC),
            }
        )
    except DuplicateKeyError:
        raise DatabaseCheckError(
            "A loader lock already exists. Verify its owner before recovery."
        ) from None
    try:
        yield
    finally:
        database.ingestion_runs.delete_one({"_id": "loader-lock", "owner": owner})


def verify_batch(
    database: MongoDatabase,
    artifact: ArtifactBatch,
    *,
    require_published: bool = True,
) -> Document:
    """Verify exact batch identifiers, BSON content, lineage and references on read-back."""
    status = database.ingestion_runs.find_one({"_id": artifact.batch_id})
    if status is None or (require_published and status.get("status") != "succeeded"):
        raise DatabaseCheckError("The logical ingestion batch is not published.")
    docs = _documents(artifact, datetime.now(UTC))
    actual = {}
    for name, values in docs.items():
        expected = {value["_id"]: value for value in values}
        if name in {*IMMUTABLE, "tournament_observations"}:
            found = {
                row["_id"]: row
                for row in database[name].find({"ingestion_batch_id": artifact.batch_id})
            }
        else:
            found = _existing(database, name, list(expected))
        if set(found) != set(expected):
            raise DatabaseCheckError(f"Database identifier sets do not match artifacts for {name}.")
        for key, value in found.items():
            _verify_identity(name, expected[key], value, artifact.batch_id)
            if (
                name == "tournament_observations"
                and require_published
                and value["verification_status"] != "verified"
            ):
                raise DatabaseCheckError("A published observation group is not verified.")
        actual[name] = found
    # Read-back equality covers expected group/parent fields; additionally resolve each against stored entities.
    relationships = (
        ("standings", "tournaments", "tournament_id"),
        ("decks", "tournaments", "tournament_id"),
        ("deck_cards", "tournaments", "tournament_id"),
        ("decks", "standings", "standing_id"),
        ("deck_cards", "decks", "deck_id"),
        ("deck_cards", "source_card_printings", "source_printing_id"),
        *((name, "tournament_observations", "observation_group_id") for name in IMMUTABLE),
        ("tournament_observations", "tournaments", "tournament_id"),
    )
    checks = []
    for child, parent, field in relationships:
        children = actual[child]
        parents = actual[parent]
        fanout: Counter[str] = Counter()
        missing = orphans = mismatches = 0
        for row in children.values():
            target_id = row.get(field)
            if target_id is None:
                missing += 1
                continue
            target = parents.get(target_id)
            if target is None:
                orphans += 1
                continue
            fanout[target_id] += 1
            if (
                parent in IMMUTABLE
                and target["observation_group_id"] != row["observation_group_id"]
            ):
                mismatches += 1
            if (
                parent == "tournament_observations"
                and target["tournament_id"] != row["tournament_id"]
            ):
                mismatches += 1
        unexpected = sum(count > 1 for count in fanout.values()) if field == "standing_id" else 0
        if orphans or mismatches or unexpected or (missing and field != "source_printing_id"):
            raise DatabaseCheckError(
                "Database reference or observation-group checks did not reconcile."
            )
        checks.append(
            {
                "parent": parent,
                "child": child,
                "field": field,
                "parent_count": len(parents),
                "child_count": len(children),
                "usable_references": sum(fanout.values()),
                "missing_references": missing,
                "orphans": orphans,
                "cross_observation_mismatches": mismatches,
                "unexpected_fanout": unexpected,
                "max_fanout": max(fanout.values(), default=0),
            }
        )
    checks.append(
        {
            "parent": "ingestion_runs",
            "child": "tournament_observations",
            "field": "ingestion_batch_id",
            "parent_count": 1,
            "child_count": len(actual["tournament_observations"]),
            "usable_references": len(actual["tournament_observations"]),
            "missing_references": 0,
            "orphans": 0,
            "cross_observation_mismatches": 0,
            "unexpected_fanout": 0,
            "max_fanout": len(actual["tournament_observations"]),
        }
    )
    if require_published and status.get("projection_status") == "current":
        for collection, expected in _projection_payloads(database, artifact):
            found = database[collection].find_one({"_id": expected["_id"]})
            if found is None:
                raise DatabaseCheckError("A published projection is missing.")
            _assert_equal(expected, found, "processing")
    return {
        "verified_counts": {name: len(rows) for name, rows in actual.items()},
        "reference_checks": checks,
        "status": status["status"],
        "projection_status": status["projection_status"],
    }


def _published_ids(database: MongoDatabase) -> list[str]:
    return [row["_id"] for row in database.ingestion_runs.find({"status": "succeeded"}, {"_id": 1})]


def select_observations(
    database: MongoDatabase,
    *,
    acquisition_id: str | None = None,
    observation_id: str | None = None,
    as_of: datetime | None = None,
    portfolio: bool | None = False,
) -> list[Document]:
    """Select one verified and published snapshot per tournament, with no silent ties."""
    query: Document = {
        "ingestion_batch_id": {
            "$in": [
                key
                for key in _published_ids(database)
                if portfolio is None or key.startswith(PORTFOLIO_BATCH_PREFIX) == portfolio
            ]
        },
        "verification_status": "verified",
    }
    if acquisition_id is not None:
        query["acquisition_run_id"] = acquisition_id
    if observation_id is not None:
        query["_id"] = observation_id
    if as_of is not None:
        if as_of.utcoffset() is None:
            raise ValueError("An as-of timestamp must be timezone aware.")
        query["observed_at"] = {"$lte": as_of.astimezone(UTC)}
    chosen = {}
    for row in database.tournament_observations.find(query).sort(
        [
            ("tournament_id", 1),
            ("observed_at", -1),
            ("_id", 1),
        ]
    ):
        previous = chosen.get(row["tournament_id"])
        if previous is not None and previous["observed_at"] == row["observed_at"]:
            if portfolio is None:
                previous_portfolio = previous["ingestion_batch_id"].startswith(
                    PORTFOLIO_BATCH_PREFIX
                )
                row_portfolio = row["ingestion_batch_id"].startswith(PORTFOLIO_BATCH_PREFIX)
                if previous_portfolio != row_portfolio:
                    if previous_portfolio:
                        chosen[row["tournament_id"]] = row
                    continue
            raise DatabaseCheckError(
                "Multiple published observations share the latest ordering timestamp."
            )
        chosen.setdefault(row["tournament_id"], row)
    return list(chosen.values())


def _update_projection(
    database: MongoDatabase, name: str, expected: Document, now: datetime
) -> int:
    found = database[name].find_one({"_id": expected["_id"]})
    if found is None:
        raise DatabaseCheckError("A published projection is missing its initial identity.")
    if _stable(expected, "processing") == _stable(found, "processing"):
        return 0
    replacement = {**expected, "created_at": found["created_at"], "updated_at": now}
    result = database[name].replace_one({"_id": expected["_id"]}, replacement)
    if not result.acknowledged or result.modified_count != 1:
        raise DatabaseCheckError("The projection update was not acknowledged.")
    read_back = database[name].find_one({"_id": expected["_id"]})
    if read_back is None:
        raise DatabaseCheckError("The updated projection could not be read back.")
    _assert_equal(expected, read_back, "processing")
    return result.modified_count


def _projection_payloads(
    database: MongoDatabase, artifact: ArtifactBatch
) -> Iterator[tuple[str, Document]]:
    affected = {row.id for row in artifact.batch.tournaments}
    for observation in select_observations(database, portfolio=None):
        if observation["tournament_id"] in affected:
            yield (
                "tournaments",
                {
                    **observation["tournament"],
                    "storage_schema_version": STORAGE_VERSION,
                    "projection_state": "published",
                    "projection_batch_id": observation["ingestion_batch_id"],
                },
            )
    ids = [row.id for row in artifact.batch.source_card_printings]
    labels: dict[str, set[str]] = defaultdict(set)
    counts: Counter[str] = Counter()
    representatives = {}
    published = _published_ids(database)
    for block in batched(ids, BATCH_SIZE):
        for card in database.deck_cards.find(
            {
                "source_printing_id": {"$in": list(block)},
                "ingestion_batch_id": {"$in": published},
            }
        ):
            key = card["source_printing_id"]
            counts[key] += 1
            if card.get("name"):
                labels[key].add(card["name"])
            if key not in representatives or card["_id"] < representatives[key]["_id"]:
                representatives[key] = card
    for printing in artifact.batch.source_card_printings:
        card = representatives.get(printing.id)
        if card is None:
            raise DatabaseCheckError("A printing projection has no published card evidence.")
        names = sorted(labels[printing.id])
        yield (
            "source_card_printings",
            {
                **printing.bson_document(),
                "storage_schema_version": STORAGE_VERSION,
                "lineage": card["lineage"],
                "processing": card["processing"],
                "observed_names": names[:5],
                "distinct_name_count": len(names),
                "observation_count": counts[printing.id],
                "name_status": "missing"
                if not names
                else "consistent"
                if len(names) == 1
                else "conflicting",
                "disposition": "accepted_with_warnings" if len(names) > 1 else "accepted",
                "projection_state": "published",
                "projection_batch_id": card["ingestion_batch_id"],
            },
        )


def _project(database: MongoDatabase, artifact: ArtifactBatch, now: datetime) -> dict[str, int]:
    changes = {"tournaments": 0, "source_card_printings": 0}
    for collection, payload in _projection_payloads(database, artifact):
        changes[collection] += _update_projection(database, collection, payload, now)
    return changes


def load_batch(
    database: MongoDatabase, artifact: ArtifactBatch, *, max_allocated_bytes: int | None = None
) -> Document:
    """Load a verified, authorized batch and publish after exact read-back."""
    if artifact.excluded:
        raise DatabaseCheckError(
            "Quarantine or rejected input blocks coherent publication of this batch."
        )
    inspect_schema(database)
    database = database.with_options(codec_options=_CODEC)
    now = datetime.now(UTC)
    docs = _documents(artifact, now)
    identifier = {"_id": artifact.batch_id}
    with _loader_lock(database):
        runs = database.ingestion_runs
        prior = runs.find_one(identifier)
        published = prior is not None and prior["status"] == "succeeded"
        initial = {
            "provider": artifact.provider,
            "acquisition_run_id": artifact.acquisition_id,
            "normalization_version": NORMALIZATION_VERSION,
            "entity_schema_version": SCHEMA_VERSION,
            "storage_schema_version": STORAGE_VERSION,
            "created_at": now,
            "expected_counts": artifact.counts,
            "excluded_count": artifact.excluded,
        }
        runs.update_one(
            identifier,
            {
                "$setOnInsert": initial,
                "$set": {
                    "status": "succeeded" if published else "loading",
                    "started_at": now,
                    "updated_at": now,
                    "inserted_counts": _ZERO,
                    "matched_counts": _ZERO,
                    "modified_counts": _ZERO,
                    "verified_counts": _ZERO,
                    "validation_failure_count": 0,
                    "projection_status": "pending",
                },
                "$inc": {"attempt_count": 1},
                "$push": {
                    "attempts": {
                        "$each": [
                            {
                                **artifact.evidence,
                                "attempt_id": uuid4().hex,
                                "executed_at": now,
                            }
                        ],
                        "$slice": -5,
                    }
                },
                "$unset": {"last_error": ""},
            },
            upsert=True,
        )
        written = {}
        proof = None
        try:
            _preflight(database, docs, artifact.batch_id)
            for name in (
                "tournament_observations",
                "tournaments",
                "source_card_printings",
                *IMMUTABLE,
            ):
                try:
                    written[name] = _bulk(database, name, docs[name])
                except _BulkFailure as error:
                    written[name] = error.counts
                    raise
            if not published:
                runs.update_one(identifier, {"$set": {"status": "validating"}})
            proof = verify_batch(database, artifact, require_published=published)
            database.tournament_observations.update_many(
                {"ingestion_batch_id": artifact.batch_id, "verification_status": "staged"},
                {"$set": {"verification_status": "verified", "updated_at": now}},
            )
            if (
                max_allocated_bytes is not None
                and database.command("dbStats")["totalSize"] > max_allocated_bytes
            ):
                raise DatabaseCheckError("Database allocation exceeds publication budget.")
            # The batch status is the sole publication gate on the standalone server.
            runs.update_one(
                identifier, {"$set": {"status": "succeeded", "completed_at": datetime.now(UTC)}}
            )
            published = True
            changes = _project(database, artifact, now)
        except Exception as error:
            runs.update_one(
                identifier,
                {
                    "$set": {
                        "status": "succeeded" if published and proof is not None else "failed",
                        "updated_at": datetime.now(UTC),
                        "completed_at": datetime.now(UTC),
                        "last_error": safe_diagnostic(error),
                        "validation_failure_count": 1,
                        "inserted_counts": {
                            name: written.get(name, (0, 0, 0))[0] for name in ENTITY_MODELS
                        },
                        "matched_counts": {
                            name: written.get(name, (0, 0, 0))[1] for name in ENTITY_MODELS
                        },
                        "modified_counts": {
                            name: written.get(name, (0, 0, 0))[2] for name in ENTITY_MODELS
                        },
                    }
                },
            )
            raise
        runs.update_one(
            identifier,
            {
                "$set": {
                    "projection_status": "current",
                    "updated_at": datetime.now(UTC),
                    "inserted_counts": {name: written[name][0] for name in ENTITY_MODELS},
                    "matched_counts": {name: written[name][1] for name in ENTITY_MODELS},
                    "modified_counts": {
                        name: written[name][2] + changes.get(name, 0) for name in ENTITY_MODELS
                    },
                    "verified_counts": {
                        name: proof["verified_counts"][name] for name in ENTITY_MODELS
                    },
                }
            },
        )
    return {
        "batch_id": artifact.batch_id,
        "status": "succeeded",
        "write_results": {
            name: {
                "inserted": result[0],
                "matched": result[1],
                "modified": result[2],
                "projection_modified": changes.get(name, 0),
            }
            for name, result in written.items()
        },
        "verified_counts": proof["verified_counts"],
    }
