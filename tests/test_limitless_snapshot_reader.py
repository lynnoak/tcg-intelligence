"""Synthetic archive fixtures and offline Limitless evidence checks."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from tcg_intelligence.adapters.limitless import (
    BASE_URL,
    SnapshotError,
    extract_records,
    load_acquisition,
)

RUN_ID = "20260101T000000Z-abcd1234"
UTC_TIME = "2026-01-01T00:00:00Z"


def build_archive(
    raw: Path,
    *,
    standings: Any = None,
    overrides: dict[str, Any] | None = None,
) -> Path:
    """Write a synthetic acquisition with paths and hashes matching its manifest."""
    root = raw / RUN_ID
    details = {
        "id": "test-event",
        "game": "PTCG",
        "name": "Synthetic tournament",
        "format": "STANDARD",
        "date": UTC_TIME,
        "players": 4,
        "isOnline": True,
        "organizer": {"id": 13},
    }
    inputs = {
        "games.json": ("/games", [{"id": "PTCG", "name": "Test game"}]),
        "tournaments.json": (
            "/tournaments?game=PTCG&limit=1",
            [
                {key: value for key, value in details.items() if key != "organizer"}
                | {"organizerId": 13}
            ],
        ),
        "tournament_details/test-event.json": ("/tournaments/test-event/details", details),
        "standings/test-event.json": (
            "/tournaments/test-event/standings",
            standings
            if standings is not None
            else [
                {
                    "player": "private-fixture-player",
                    "name": "private-fixture-display",
                    "placing": 1,
                    "decklist": {
                        "pokemon": [
                            {"set": "TEST", "number": "001a", "name": "Synthetic card", "count": 60}
                        ],
                        "trainer": [],
                        "energy": [],
                    },
                },
                {"player": "p2", "placing": None, "decklist": None},
                {"player": "p3", "placing": 20},
                {"player": "p4", "decklist": {}},
            ],
        ),
    }
    requests = []
    for filename, (route, payload) in inputs.items():
        file = root / filename
        file.parent.mkdir(parents=True, exist_ok=True)
        body = json.dumps((overrides or {}).get(filename, payload)).encode()
        file.write_bytes(body)
        requests.append(
            {
                "url": BASE_URL + route,
                "file": filename,
                "status": 200,
                "utc": UTC_TIME,
                "params": {"game": "PTCG", "limit": 1} if filename == "tournaments.json" else {},
                "outcome": "success",
                "sha256": hashlib.sha256(body).hexdigest(),
            }
        )
    manifest = {
        "run_id": RUN_ID,
        "source": "Limitless Play",
        "api_base_url": BASE_URL,
        "game": {"id": "PTCG"},
        "collection_timestamp_utc": UTC_TIME,
        "run_timestamp_utc": UTC_TIME,
        "selected_tournament_ids": ["test-event"],
        "requests": requests,
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def test_extract_exact_boundaries_and_lineage(tmp_path: Path) -> None:
    build_archive(tmp_path)
    acquisition = load_acquisition(tmp_path, RUN_ID)
    rows = extract_records(acquisition)
    assert {key: len(value) for key, value in rows.items()} == {
        "games": 1,
        "listings": 1,
        "details": 1,
        "standings": 4,
        "decklists": 2,
        "cards": 1,
    }
    detail = rows["details"][0].lineage
    assert detail.tournament_id == "test-event" and detail.pointer == ""
    standing = rows["standings"][0].lineage
    assert standing.pointer == "/0" and standing.position == 0
    assert standing.acquired_at == UTC_TIME and standing.run_id == RUN_ID
    assert standing.endpoint.endswith("/standings") and standing.sha256
    assert rows["standings"][1].value["placing"] is None
    assert rows["standings"][2].value["placing"] == 20
    card = rows["cards"][0]
    assert card.value["number"] == "001a" and card.category == "pokemon"
    assert card.lineage.pointer == "/0/decklist/pokemon/0"
    assert card.parent_id == rows["decklists"][0].lineage.snapshot_record_id
    assert card.standing_id == standing.snapshot_record_id
    assert rows["decklists"][1].value == {}
    assert extract_records(acquisition)["cards"][0].lineage.snapshot_record_id == (
        card.lineage.snapshot_record_id
    )
    assert "private-fixture" not in repr(rows["standings"][0])


@pytest.mark.parametrize(
    "operation", ["modify", "remove", "extra", "duplicate_manifest_file", "endpoint"]
)
def test_rejects_integrity_or_manifest_mismatch(tmp_path: Path, operation: str) -> None:
    root = build_archive(tmp_path)
    file = root / "games.json"
    if operation == "modify":
        file.write_text("[]", encoding="utf-8")
    elif operation == "remove":
        file.unlink()
    elif operation == "extra":
        (root / "duplicate.json").write_text("[]", encoding="utf-8")
    else:
        manifest_path = root / "manifest.json"
        manifest = json.loads(manifest_path.read_bytes())
        if operation == "endpoint":
            manifest["requests"][0]["url"] = BASE_URL + "/tournaments"
        else:
            manifest["requests"].append(manifest["requests"][0])
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(SnapshotError):
        load_acquisition(tmp_path, RUN_ID)


@pytest.mark.parametrize("standings", [{"data": []}, [42]])
def test_rejects_malformed_standings_root(tmp_path: Path, standings: Any) -> None:
    build_archive(tmp_path, standings=standings)
    with pytest.raises(SnapshotError, match="array of objects"):
        extract_records(load_acquisition(tmp_path, RUN_ID))


def test_same_value_records_keep_distinct_snapshot_positions(tmp_path: Path) -> None:
    build_archive(tmp_path, standings=[{"player": "same"}, {"player": "same"}])
    rows = extract_records(load_acquisition(tmp_path, RUN_ID))["standings"]
    assert [row.lineage.pointer for row in rows] == ["/0", "/1"]
    assert len({row.lineage.snapshot_record_id for row in rows}) == 2
