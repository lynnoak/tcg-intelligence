"""Strict, portable entity model tests without a database connection."""

import json
from datetime import UTC, datetime, timedelta, timezone

import pytest
from bson import BSON
from bson.codec_options import CodecOptions
from pydantic import ValidationError

from tcg_intelligence.models import DeckCard, Standing
from tcg_intelligence.models.common import Processing, SourceEvidence, identity


def _entity() -> dict:
    return {
        "id": "test",
        "provider": "synthetic",
        "game": "PTCG",
        "lineage": SourceEvidence(
            provider="synthetic",
            game="PTCG",
            acquisition_run_id="synthetic-run",
            snapshot_observation_id="a" * 64,
            endpoint="/standings",
            snapshot_path="test/source.json",
            sha256="b" * 64,
            pointer="/0",
            acquired_at=datetime(2026, 1, 1, tzinfo=UTC),
        ),
        "processing": Processing(
            schema_version=1,
            normalization_version="test/1",
            processed_at=datetime(2026, 1, 2, tzinfo=UTC),
        ),
        "disposition": "accepted",
    }


@pytest.mark.parametrize("quantity", [True, "60", 60.0, -1, 0, 2**63])
def test_deck_card_rejects_non_native_or_unrepresentable_quantities(quantity: object) -> None:
    with pytest.raises(ValidationError):
        DeckCard(
            **_entity(),
            tournament_id="t",
            observation_group_id="g",
            deck_id="d",
            category="pokemon",
            ordinal=0,
            quantity=quantity,
        )


def test_missing_null_and_bson_types() -> None:
    arguments = {
        **_entity(),
        "tournament_id": "t",
        "observation_group_id": "g",
        "decklist_state": "missing",
    }
    omitted = Standing(**arguments)
    explicit = Standing(**arguments, placement=None)
    assert "placement" not in omitted.json_record()
    assert explicit.json_record()["placement"] is None
    assert json.loads(json.dumps(explicit.json_record())) == explicit.json_record()
    decoded = BSON.encode(explicit.bson_document()).decode(CodecOptions(tz_aware=True))
    assert decoded["_id"] == "test" and decoded["placement"] is None
    assert decoded["lineage"]["acquired_at"].utcoffset() == timedelta(0)
    assert decoded["processing"]["processed_at"] == datetime(2026, 1, 2, tzinfo=UTC)
    assert "created_at" not in decoded


def test_datetime_semantics_and_lineage_path_are_validated() -> None:
    data = _entity()["lineage"].bson_document()
    data["acquired_at"] = datetime(2026, 1, 1, 1, tzinfo=timezone(timedelta(hours=1)))
    assert SourceEvidence(**data).acquired_at == datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(ValidationError, match="timezone-aware"):
        SourceEvidence(**(data | {"acquired_at": datetime(2026, 1, 1)}))
    for location in ("../source.json", "/source.json", "C:\\source.json"):
        with pytest.raises(ValidationError, match="relative"):
            SourceEvidence(**(data | {"snapshot_path": location}))


def test_identifiers_are_deterministic_and_namespace_scoped() -> None:
    original = identity("tournament", "p", "PTCG", "001")
    assert original == identity("tournament", "p", "PTCG", "001")
    assert original != identity("tournament", "q", "PTCG", "001")
    assert original != identity("tournament", "p", "other", "001")
    assert original != identity("tournament", "p", "PTCG", 1)
    assert identity("entry", "a,b", "c") != identity("entry", "a", "b,c")
