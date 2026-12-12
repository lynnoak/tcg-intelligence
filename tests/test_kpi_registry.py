"""Offline reconciliation and evidence-scoped readiness regression checks."""

import json
from pathlib import Path
from shutil import copytree

import pytest
from pydantic import ValidationError

from tcg_intelligence.metrics.catalog import read_catalog
from tcg_intelligence.metrics.models import Registry
from tcg_intelligence.metrics.registry import ROOT, build_registry, summarize, write_reports
from tcg_intelligence.metrics.requirements import field_mapping


@pytest.fixture(scope="module")
def registry() -> Registry:
    return build_registry()[0]


def test_catalog_is_preserved_and_registry_round_trips(registry: Registry) -> None:
    catalog, _ = read_catalog(ROOT / "docs" / "business")
    assert [metric.canonical for metric in registry.metrics] == catalog
    assert len({metric.canonical.id for metric in registry.metrics}) == 148
    assert Registry.model_validate_json(registry.model_dump_json()) == registry
    data = registry.model_dump()
    data["metrics"][-1] = data["metrics"][0]
    with pytest.raises(ValidationError, match="148 unique"):
        Registry.model_validate(data)


@pytest.mark.parametrize("defect", ["missing", "duplicate", "mismatched_bundle", "malformed_block"])
def test_drift_fails_closed(tmp_path: Path, defect: str) -> None:
    business = tmp_path / "business"
    copytree(ROOT / "docs" / "business", business)
    source = business / "tournament_intelligence.md"
    body = source.read_text(encoding="utf-8")
    start = body.index("### B1-001")
    end = body.index("### B1-002")
    section = body[start:end]
    replacements = {
        "missing": "",
        "duplicate": section * 2,
        "mismatched_bundle": section.replace(
            "[T](metric_data_requirements.md#t)", "[N](metric_data_requirements.md#n)"
        ),
        "malformed_block": section + "An unexpected paragraph.\n\n",
    }
    source.write_text(body[:start] + replacements[defect] + body[end:], encoding="utf-8")
    with pytest.raises(ValueError):
        read_catalog(business)


@pytest.mark.parametrize(
    "path", ["standings.player.id", "players._id", "decks.categories", "tournaments.organizer"]
)
def test_invalid_or_non_scalar_fields_fail(path: str) -> None:
    with pytest.raises(ValueError):
        field_mapping(path, required=True)


def test_native_bson_type_and_nested_nullability() -> None:
    clock = field_mapping("tournaments.scheduled_start_at", required=True)
    identity = field_mapping("standings.archetype.source_archetype_id", required=True)
    assert clock.json_type == "date-time" and "date" in clock.bson_types
    assert clock.nullable and clock.omittable
    assert identity.nullable and identity.omittable and identity.h1_state == "partial"


def test_readiness_independence_and_canonical_prerequisites(registry: Registry) -> None:
    rows = {metric.canonical.id: metric for metric in registry.metrics}
    count = rows["B1-001"]
    assert count.readiness.structural == "mapped"
    assert count.readiness.analytical == "exploratory"
    assert count.readiness.real_database == "retention_blocked"
    assert count.canonical.implementation == "PLANNED"
    assert "completion" in rows["B4-005"].blockers
    assert rows["B4-005"].readiness.semantic == "unverified"
    assert {"player_identity", "player_permission", "history"} <= set(rows["B2-006"].blockers)
    assert rows["B2-006"].readiness.access == "additional_permission_required"
    assert {"prices", "product_mapping", "printing_mapping"} <= set(rows["C4-001"].blockers)
    assert "card_catalog" in rows["C2-007"].blockers
    coverage = rows["C8-001"]
    assert "completion" not in coverage.blockers
    assert coverage.readiness.coverage == "partial"
    assert "decks" not in coverage.required_entities
    assert "gameplay_mapping" not in rows["C1-001"].blockers
    assert "gameplay_mapping" in rows["C4-002"].blockers


def test_mvp_is_canonical_and_rejects_non_p0(tmp_path: Path, registry: Registry) -> None:
    selected = [metric for metric in registry.metrics if metric.mvp]
    assert len(selected) == 15
    assert all(metric.canonical.priority == "P0" and not metric.blockers for metric in selected)
    copytree(ROOT / "docs" / "business", tmp_path / "docs" / "business")
    config = tmp_path / "configs" / "metrics"
    copytree(ROOT / "configs" / "metrics", config)
    path = config / "mvp_selection.json"
    choices = json.loads(path.read_text(encoding="utf-8"))
    choices["B1-009"] = choices.pop("B1-001")
    path.write_text(json.dumps(choices), encoding="utf-8")
    with pytest.raises(ValueError, match="existing P0"):
        build_registry(tmp_path)


def test_reports_are_deterministic(tmp_path: Path, registry: Registry) -> None:
    evidence = build_registry()[1]
    left, right = tmp_path / "left", tmp_path / "right"
    write_reports(registry, evidence, left)
    write_reports(registry, evidence, right)
    assert {file.name: file.read_bytes() for file in left.iterdir()} == {
        file.name: file.read_bytes() for file in right.iterdir()
    }
    summary = summarize(registry)
    assert sum(summary["h1_blocker_counts"].values()) == 148
    assert summary["dependencies"]["history"]["sole_h1_blocker"]
    assert summary["dependencies"]["real_db_retention"]["blocks_h1"] == []
