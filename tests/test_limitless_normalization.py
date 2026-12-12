"""Synthetic normalization, replay, diagnostics and integrity tests."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from test_limitless_snapshot_reader import RUN_ID, build_archive

from tcg_intelligence.adapters.limitless import load_acquisition
from tcg_intelligence.normalization.limitless import NormalizationFailure, normalize_acquisition
from tcg_intelligence.normalization.workflow import validate_references, write_normalization

NOW = datetime(2026, 1, 2, tzinfo=UTC)


def _deck(*entries: object) -> dict:
    return {"pokemon": list(entries), "trainer": [], "energy": []}


def _card(name: str = "Synthetic card", count: object = 60) -> dict:
    return {"name": name, "set": "TEST", "number": "001a", "count": count}


def test_full_snapshot_lineage_and_nulls(tmp_path: Path) -> None:
    build_archive(tmp_path)
    batch = normalize_acquisition(load_acquisition(tmp_path, RUN_ID), NOW)
    summary = validate_references(batch)
    assert summary == {
        "tournament_groups": 1,
        "tournament_references": 7,
        "standing_references": 2,
        "deck_references": 1,
        "source_printing_references": 1,
    }
    tournament = batch.tournaments[0]
    assert tournament.completion_status == "unknown"
    assert tournament.observed_standing_count == tournament.reported_participant_count == 4
    assert batch.groups[0].standings.pointer == ""
    assert batch.groups[0].detail.sha256 != batch.groups[0].standings.sha256
    assert {row.observation_group_id for row in batch.standings} == {batch.groups[0].id}
    assert batch.standings[1].json_record()["placement"] is None
    assert batch.standings[2].placement == 20
    assert "placement" not in batch.standings[3].json_record()
    assert [row.decklist_state for row in batch.standings] == [
        "present",
        "null",
        "missing",
        "empty",
    ]
    assert batch.decks[0].size_status == "expected" and batch.decks[0].legality_status == "unknown"
    assert batch.decks[1].structural_status == "empty"
    assert batch.deck_cards[0].collector_number == "001a"
    assert batch.deck_cards[0].lineage.pointer == "/0/decklist/pokemon/0"
    assert batch.source_card_printings[0].observation_count == 1


def test_repeated_acquisition_changes_observations_and_preserves_business_identity(
    tmp_path: Path,
) -> None:
    source = build_archive(tmp_path)
    original = normalize_acquisition(load_acquisition(tmp_path, RUN_ID), NOW)
    new_run = "20260102T000000Z-abcd1234"
    replacement = tmp_path / new_run
    replacement.mkdir()
    for path in source.rglob("*.json"):
        target = replacement / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        content = path.read_bytes()
        if path.name == "manifest.json":
            content = content.replace(RUN_ID.encode(), new_run.encode())
        target.write_bytes(content)
    later = normalize_acquisition(load_acquisition(tmp_path, new_run), NOW)
    assert original.tournaments[0].id == later.tournaments[0].id
    assert original.source_card_printings[0].id == later.source_card_printings[0].id
    assert original.groups[0].id != later.groups[0].id
    for name in ("standings", "decks", "deck_cards"):
        assert {item.id for item in original.collections()[name]}.isdisjoint(
            item.id for item in later.collections()[name]
        )


def test_precedence_uses_detail_null_and_retains_conflict_evidence(tmp_path: Path) -> None:
    build_archive(
        tmp_path,
        overrides={
            "tournament_details/test-event.json": {
                "id": "test-event",
                "game": "PTCG",
                "name": None,
                "players": 0,
                "organizer": {"name": "Synthetic organizer"},
            }
        },
    )
    batch = normalize_acquisition(load_acquisition(tmp_path, RUN_ID), NOW)
    tournament = batch.tournaments[0]
    assert tournament.json_record()["name"] is None
    assert tournament.format_id == "STANDARD" and tournament.scheduled_start_at is not None
    assert tournament.reported_participant_count == 0 and tournament.observed_standing_count == 4
    assert tournament.organizer.source_organizer_id == "13"
    conflicts = [issue for issue in batch.issues if issue.code == "endpoint_field_conflict"]
    assert {issue.source_path for issue in conflicts} == {"/name", "/players"}
    assert all(issue.comparison.pointer == "/0" for issue in conflicts)


def test_identity_conflict_yields_only_rejection_artifacts(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    output = tmp_path / "interim"
    build_archive(
        raw,
        overrides={
            "tournament_details/test-event.json": {
                "id": "different",
                "game": "PTCG",
            }
        },
    )
    with pytest.raises(NormalizationFailure, match="identity conflict"):
        write_normalization(raw, output, RUN_ID)
    issues_file = next(output.rglob("validation_issues.jsonl"))
    issue = json.loads(issues_file.read_bytes())
    assert issue["code"] == "tournament_identity_conflict"
    assert issue["disposition"] == "rejected" and issue["severity"] == "critical"
    assert len(list(output.rglob("tournaments.jsonl"))) == 0


def test_invalid_structure_and_quantities_keep_quarantined_observations(tmp_path: Path) -> None:
    build_archive(
        tmp_path,
        standings=[
            {"decklist": _deck(_card(count=True), _card(count=None))},
            {"decklist": _deck(None, _card())},
            {"decklist": 7},
        ],
    )
    batch = normalize_acquisition(load_acquisition(tmp_path, RUN_ID), NOW)
    assert len(batch.deck_cards) == 4 and len(batch.decks) == 3
    assert all(card.disposition == "quarantined" for card in batch.deck_cards)
    assert "quantity" not in batch.deck_cards[0].json_record()
    assert batch.deck_cards[1].json_record()["quantity"] is None
    assert batch.deck_cards[2].lineage.pointer.endswith("/pokemon/0")
    assert batch.decks[0].quantity_completeness == "incomplete"
    assert batch.decks[1].disposition == batch.decks[2].disposition == "quarantined"
    assert batch.source_card_printings == []
    assert validate_references(batch)["deck_references"] == 4


def test_printing_projection_preserves_entries_and_conflicting_names(tmp_path: Path) -> None:
    build_archive(
        tmp_path, standings=[{"decklist": _deck(_card("Label A", 20), _card("Label B", 40))}]
    )
    batch = normalize_acquisition(load_acquisition(tmp_path, RUN_ID), NOW)
    first, second = batch.deck_cards
    assert first.id != second.id
    assert first.source_printing_id == second.source_printing_id
    assert batch.decks[0].size_status == "expected"
    assert len(batch.source_card_printings) == 1
    printing = batch.source_card_printings[0]
    assert printing.name_status == "conflicting" and printing.observed_names == [
        "Label A",
        "Label B",
    ]
    assert printing.observation_count == 2
    assert sum(issue.code == "duplicate_source_printing_in_deck" for issue in batch.issues) == 2
    assert sum(issue.code == "conflicting_printing_names" for issue in batch.issues) == 1


def test_unexpected_and_unsupported_deck_sizes(tmp_path: Path) -> None:
    build_archive(
        tmp_path,
        standings=[
            {"decklist": _deck(_card(count=59))},
            {"decklist": _deck(_card()) | {"unknown": []}},
        ],
    )
    acquisition = load_acquisition(tmp_path, RUN_ID)
    batch = normalize_acquisition(acquisition, NOW)
    assert [deck.size_status for deck in batch.decks] == ["unexpected", "not_assessable"]
    detail = next(item for item in acquisition.snapshots if item.entity == "details")
    detail.payload["format"] = "GLC"
    unsupported = normalize_acquisition(acquisition, NOW)
    assert all(
        deck.expected_size is None and deck.size_status == "not_applicable"
        for deck in unsupported.decks
    )
    assert all(deck.legality_status == "unknown" for deck in unsupported.decks)


def test_reference_mismatch_is_rejected(tmp_path: Path) -> None:
    build_archive(tmp_path)
    batch = normalize_acquisition(load_acquisition(tmp_path, RUN_ID), NOW)
    batch.deck_cards[0] = batch.deck_cards[0].model_copy(update={"observation_group_id": "other"})
    with pytest.raises(NormalizationFailure, match="incoherent group"):
        validate_references(batch)


def test_written_replay_hashes_and_privacy(tmp_path: Path) -> None:
    raw, interim = tmp_path / "raw", tmp_path / "interim"
    root = build_archive(raw)
    before = {path: path.read_bytes() for path in root.rglob("*.json")}
    first, second = (write_normalization(raw, interim, RUN_ID) for _ in range(2))
    assert first != second
    manifests = [
        json.loads((path / "normalization_manifest.json").read_bytes()) for path in (first, second)
    ]
    for path, manifest in zip((first, second), manifests, strict=True):
        assert manifest["input_hashes_reverified"]
        for name, metadata in manifest["outputs"].items():
            data = (path / name).read_bytes()
            assert hashlib.sha256(data).hexdigest() == metadata["sha256"]
            assert b"private-fixture" not in data
    for name, metadata in manifests[0]["outputs"].items():
        if "stable_content_sha256" in metadata:
            assert (
                metadata["stable_content_sha256"]
                == manifests[1]["outputs"][name]["stable_content_sha256"]
            )
    assert before == {path: path.read_bytes() for path in root.rglob("*.json")}
