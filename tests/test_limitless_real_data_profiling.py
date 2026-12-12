"""Exercise the real-data workflow with synthetic data only."""

import hashlib
import json
from pathlib import Path

import pytest
from test_limitless_snapshot_reader import RUN_ID, build_archive

from tcg_intelligence.adapters.limitless import SnapshotError, extract_records, load_acquisition
from tcg_intelligence.adapters.limitless_profiling import (
    deck_diagnostic,
    profile_acquisition,
    source_conflicts,
)


@pytest.mark.parametrize(
    ("standing", "diagnostic"),
    [
        ({}, ("missing", None)),
        ({"decklist": None}, ("null", None)),
        ({"decklist": {}}, ("empty", None)),
        ({"decklist": 7}, ("invalid", None)),
        ({"decklist": {"pokemon": [{"count": 1}], "trainer": [], "energy": []}}, ("incomplete", 1)),
        (
            {"decklist": {"pokemon": [{"count": "1"}], "trainer": [], "energy": []}},
            ("incomplete", None),
        ),
    ],
)
def test_deck_states_are_distinct(standing: dict, diagnostic: tuple) -> None:
    assert deck_diagnostic(standing) == diagnostic


def test_conflict_reports_have_references_but_no_source_values(tmp_path: Path) -> None:
    build_archive(
        tmp_path,
        overrides={
            "tournament_details/test-event.json": {
                "id": "test-event",
                "game": "PTCG",
                "name": "private-detail-marker",
                "players": 5,
            }
        },
    )
    rows = source_conflicts(extract_records(load_acquisition(tmp_path, RUN_ID)))
    name = rows[0]
    assert name["comparable_pairs"] == name["conflicts"] == 1
    assert name["evidence_refs"][0]["listing"]["pointer"] == "/0"
    assert "private-detail-marker" not in json.dumps(rows)


def test_profile_outputs_are_versioned_private_and_reproducible(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    interim = tmp_path / "interim"
    source = build_archive(raw)
    before = {path: path.read_bytes() for path in source.rglob("*.json")}
    first = profile_acquisition(raw, interim, RUN_ID)
    second = profile_acquisition(raw, interim, RUN_ID)
    assert first != second
    manifest = json.loads((second / "profiling_manifest.json").read_bytes())
    assert manifest["input_hashes_reverified"] and manifest["complete"]
    assert set(manifest["outputs"]) == {path.name for path in second.iterdir()} - {
        "profiling_manifest.json"
    }
    for name, metadata in manifest["outputs"].items():
        payload = (second / name).read_bytes()
        assert hashlib.sha256(payload).hexdigest() == metadata["sha256"]
        assert b"private-fixture" not in payload
    joins = [json.loads(row) for row in (second / "join_coverage.jsonl").read_bytes().splitlines()]
    assert joins[0]["evidence_basis"] == "source_provided"
    assert joins[1]["evidence_basis"] == "extraction_derived"
    assert joins[1]["join_coverage"]["matched_child_records"] == 4
    summary = json.loads((second / "profiling_summary.json").read_bytes())
    assert summary["entity_counts"]["standings"] == 4
    assert summary["historical_recount"]["observed_top16"] == 1
    assert summary["completion_unknown"] == 1
    assert before == {path: path.read_bytes() for path in source.rglob("*.json")}


def test_failed_integrity_creates_no_profile(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    interim = tmp_path / "interim"
    source = build_archive(raw)
    (source / "games.json").write_text("[]", encoding="utf-8")
    with pytest.raises(SnapshotError, match="SHA-256"):
        profile_acquisition(raw, interim, RUN_ID)
    assert not interim.exists()
