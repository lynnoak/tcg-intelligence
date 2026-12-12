"""Verify and extract logical records from an archived Limitless Play run."""

import hashlib
import re
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from tcg_intelligence.profiling import json_pointer, strict_json_loads

PROVIDER = "limitless_play"
BASE_URL = "https://play.limitlesstcg.com/api"
CARD_GROUPS = ("pokemon", "trainer", "energy")
RUN_ID_PATTERN = r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}"
type Record = dict[str, Any]


class SnapshotError(ValueError):
    """The local acquisition evidence cannot safely be profiled."""


@dataclass(frozen=True, slots=True)
class Lineage:
    provider: str
    game: str | None
    run_id: str
    endpoint: str
    file: str
    sha256: str
    tournament_id: str | None
    position: int | None
    pointer: str
    acquired_at: str

    @property
    def snapshot_record_id(self) -> str:
        """Return a deterministic identifier scoped to this acquisition and pointer."""
        key = f"{self.provider}\x00{self.run_id}\x00{self.file}\x00{self.sha256}\x00{self.pointer}"
        return hashlib.sha256(key.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class SourceRecord:
    value: Any = field(repr=False)
    lineage: Lineage
    parent_id: str | None = None
    category: str | None = None
    standing_id: str | None = None


@dataclass(frozen=True, slots=True)
class Snapshot:
    entity: str
    lineage: Lineage
    payload: Any = field(repr=False)
    status: int
    rate_headers: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Acquisition:
    run_id: str
    acquired_at: str
    run_timestamp: str
    game: str
    manifest_sha256: str
    selected_ids: tuple[str, ...]
    request_statuses: tuple[int | None, ...]
    snapshots: tuple[Snapshot, ...]


def _utc(value: Any) -> str:
    try:
        parsed = datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        raise SnapshotError("Acquisition timestamp is invalid.") from None
    if parsed is None or parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
        raise SnapshotError("Acquisition timestamp must be timezone-aware UTC.")
    return value


def _file_bytes(root: Path, relative: str) -> bytes:
    location = root / relative
    if location.resolve() != root / relative or not location.is_file():
        raise SnapshotError("Snapshot file is missing or resolves outside its declared location.")
    with location.open("rb") as stream:
        data = stream.read(16 * 1024 * 1024 + 1)
    if len(data) > 16 * 1024 * 1024:
        raise SnapshotError("Snapshot exceeds the local reader byte limit.")
    return data


def _inventory(ids: tuple[str, ...]) -> dict[str, tuple[str, str, str | None]]:
    expected = {
        "games.json": ("games", "/games", None),
        "tournaments.json": ("listings", "/tournaments", None),
    }
    for identifier in ids:
        expected[f"tournament_details/{identifier}.json"] = (
            "details",
            f"/tournaments/{identifier}/details",
            identifier,
        )
        expected[f"standings/{identifier}.json"] = (
            "standings",
            f"/tournaments/{identifier}/standings",
            identifier,
        )
    return expected


def load_acquisition(raw_root: Path, run_id: str) -> Acquisition:
    """Validate the existing manifest and hashes before decoding any response bodies."""
    if not re.fullmatch(RUN_ID_PATTERN, run_id):
        raise SnapshotError("Invalid acquisition run identifier.")
    base = raw_root.resolve()
    root = base / run_id
    if root.resolve() != root:
        raise SnapshotError("Acquisition directory must remain inside the configured raw root.")
    body = _file_bytes(root, "manifest.json")
    manifest = strict_json_loads(body)
    if not isinstance(manifest, dict) or (
        manifest.get("run_id"),
        manifest.get("source"),
        manifest.get("api_base_url"),
    ) != (run_id, "Limitless Play", BASE_URL):
        raise SnapshotError(
            "Acquisition manifest identity does not match the selected source and run."
        )
    game = manifest.get("game")
    if not isinstance(game, dict) or not isinstance(game.get("id"), str) or not game["id"]:
        raise SnapshotError("Acquisition manifest has no source game identifier.")
    ids = manifest.get("selected_tournament_ids")
    if (
        not isinstance(ids, list)
        or not ids
        or any(
            not isinstance(item, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", item) for item in ids
        )
        or len(set(ids)) != len(ids)
    ):
        raise SnapshotError("Selected tournament identifiers are invalid or duplicated.")
    expected = _inventory(tuple(ids))
    actual = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*.json")
        if path.is_file() and path != root / "manifest.json"
    }
    if actual != expected.keys():
        raise SnapshotError(
            "Response inventory does not match the selected tournament identifiers."
        )
    requests = manifest.get("requests")
    if not isinstance(requests, list) or any(not isinstance(item, dict) for item in requests):
        raise SnapshotError("Invalid request history in acquisition manifest.")
    verified = {}
    statuses = []
    for entry in requests:
        status = entry.get("status")
        if status is not None and (type(status) is not int or not 100 <= status <= 599):
            raise SnapshotError("Invalid HTTP status in acquisition manifest.")
        statuses.append(status)
        if entry.get("outcome") != "success" and entry.get("file") is None:
            continue
        filename = entry.get("file")
        if not isinstance(filename, str) or filename not in expected or filename in verified:
            raise SnapshotError("Unexpected or duplicate response file in acquisition manifest.")
        entity, endpoint, tournament_id = expected[filename]
        if entry.get("outcome") != "success" or status is None or not 200 <= status < 300:
            raise SnapshotError("Response file has no successful HTTP status.")
        address = entry.get("url")
        if not isinstance(address, str):
            raise SnapshotError("Missing request endpoint in acquisition manifest.")
        url = urlsplit(address)
        params = entry.get("params")
        if (
            not isinstance(params, dict)
            or (url.scheme, url.netloc, url.path, url.fragment)
            != ("https", "play.limitlesstcg.com", f"/api{endpoint}", "")
            or (parse_qs(url.query) != {key: [str(value)] for key, value in params.items()})
            or (entity != "listings" and params)
            or (
                entity == "listings"
                and (
                    params.keys() - {"game", "limit"}
                    or params.get("game") != game["id"]
                    or type(params.get("limit")) is not int
                    or params["limit"] < len(ids)
                )
            )
        ):
            raise SnapshotError("Endpoint or query does not match the archived response.")
        data = _file_bytes(root, filename)
        digest = hashlib.sha256(data).hexdigest()
        if digest != entry.get("sha256"):
            raise SnapshotError(f"SHA-256 mismatch for {entity} response.")
        headers = entry.get("rate_limits", {})
        if not isinstance(headers, dict):
            raise SnapshotError("Invalid rate-limit metadata in acquisition manifest.")
        lineage = Lineage(
            PROVIDER,
            game["id"],
            run_id,
            endpoint,
            filename,
            digest,
            tournament_id,
            None,
            "",
            _utc(entry.get("utc")),
        )
        verified[filename] = (entity, lineage, data, status, tuple(sorted(headers)))
    if verified.keys() != expected.keys():
        raise SnapshotError("Acquisition manifest does not cover every response file.")

    snapshots = tuple(
        Snapshot(entity, lineage, strict_json_loads(data), status, headers)
        for entity, lineage, data, status, headers in verified.values()
    )
    return Acquisition(
        run_id,
        _utc(manifest.get("collection_timestamp_utc")),
        _utc(manifest.get("run_timestamp_utc")),
        game["id"],
        hashlib.sha256(body).hexdigest(),
        tuple(ids),
        tuple(statuses),
        snapshots,
    )


def _make_record(
    value: Any,
    lineage: Lineage,
    steps: tuple[str | int, ...],
    position: int | None,
    *,
    parent_id: str | None = None,
    category: str | None = None,
    standing_id: str | None = None,
) -> SourceRecord:
    return SourceRecord(
        value,
        replace(lineage, pointer=json_pointer(steps), position=position),
        parent_id,
        category,
        standing_id,
    )


def extract_records(acquisition: Acquisition) -> dict[str, list[SourceRecord]]:
    """Extract root records and observed deck/card nodes without normalizing values."""
    collections: dict[str, list[SourceRecord]] = {
        name: [] for name in ("games", "listings", "details", "standings", "decklists", "cards")
    }
    for snapshot in acquisition.snapshots:
        entity, payload, lineage = snapshot.entity, snapshot.payload, snapshot.lineage
        if entity == "details":
            if not isinstance(payload, dict) or payload.get("id") != lineage.tournament_id:
                raise SnapshotError("Tournament detail identity does not match its endpoint.")
            if payload.get("game") != acquisition.game:
                raise SnapshotError("Tournament detail game does not match the acquisition game.")
            collections[entity].append(_make_record(payload, lineage, (), None))
            continue
        if not isinstance(payload, list) or any(not isinstance(row, dict) for row in payload):
            raise SnapshotError(f"{entity} response must be an array of objects.")
        for index, row in enumerate(payload):
            context = lineage
            if entity == "games":
                context = replace(lineage, game=row.get("id"))
            if entity == "listings":
                if row.get("game") != acquisition.game:
                    raise SnapshotError(
                        "Tournament listing game does not match the acquisition game."
                    )
                if row.get("id") not in acquisition.selected_ids:
                    raise SnapshotError(
                        "Tournament listing identifier is outside the selected records."
                    )
                context = replace(lineage, tournament_id=row.get("id"))
            record = _make_record(row, context, (index,), index)
            collections[entity].append(record)
            if entity != "standings" or row.get("decklist") is None:
                continue
            standing_id = record.lineage.snapshot_record_id
            deck = _make_record(
                row["decklist"], lineage, (index, "decklist"), None, parent_id=standing_id
            )
            collections["decklists"].append(deck)
            if isinstance(deck.value, dict):
                for category, entries in deck.value.items():
                    if isinstance(entries, list):
                        collections["cards"].extend(
                            _make_record(
                                card,
                                lineage,
                                (index, "decklist", category, offset),
                                offset,
                                parent_id=deck.lineage.snapshot_record_id,
                                category=category,
                                standing_id=standing_id,
                            )
                            for offset, card in enumerate(entries)
                        )
    if {record.lineage.tournament_id for record in collections["listings"]} != set(
        acquisition.selected_ids
    ) or not any(record.lineage.game == acquisition.game for record in collections["games"]):
        raise SnapshotError("Listing or game catalog identities do not match the selected records.")
    return collections
