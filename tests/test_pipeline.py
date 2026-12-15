"""Offline checks for explicit pipeline scope, reuse and failure propagation."""

from pathlib import Path
from shutil import copytree
from unittest.mock import MagicMock

import pytest

from tcg_intelligence.config import Settings
from tcg_intelligence.metrics.registry import ROOT
from tcg_intelligence.pipeline.models import Inputs, Manifest
from tcg_intelligence.pipeline.runner import ConfigurationError, run_pipeline, validate_inputs
from tcg_intelligence.pipeline.synthetic import synthetic_target
from tcg_intelligence.storage.mongodb import DatabaseCheckError

OUTPUT = Path("data/processed/p")
TARGET = "tcg_intelligence_ingestion_test_01234567"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    copytree(ROOT / "docs" / "business", tmp_path / "docs" / "business")
    copytree(ROOT / "configs" / "metrics", tmp_path / "configs" / "metrics")
    return Settings(project_root=tmp_path)


def synthetic(**overrides: object) -> Inputs:
    """Build explicit options for a synthetic test."""
    return Inputs.model_validate(
        {
            "mode": "synthetic",
            "intent": "dry-run",
            "evidence_context": "synthetic",
            "output_dir": OUTPUT,
            **overrides,
        }
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"intent": "apply"},
        {"output_dir": Path("data/raw/reports")},
        {"output_dir": Path("data/processed/../processed/bad")},
        {"run_id": "20261210T142049Z-f8e714e7"},
        {"evidence_context": "h1"},
        {"target_database": "tcg_intelligence"},
        {"reuse_from": "../untrusted"},
        {"interrupt": True},
    ],
)
def test_invalid_combinations(settings: Settings, overrides: dict) -> None:
    with pytest.raises(ConfigurationError):
        validate_inputs(synthetic(**overrides), settings)


def _stages(manifest: Manifest) -> dict[str, str]:
    return {stage.name: stage.status for stage in manifest.stages}


def test_dry_run_never_opens_database(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    def unexpected(_: Settings) -> None:
        pytest.fail("A dry-run tried to contact MongoDB.")

    monkeypatch.setattr("tcg_intelligence.pipeline.runner.open_business_database", unexpected)
    result = run_pipeline(synthetic(), settings)
    stages = _stages(result)
    assert result.outcome == "succeeded"
    assert stages["schema"] == stages["ingestion"] == stages["metric_validation"] == "skipped"
    assert stages["registry"] == stages["gaps"] == stages["reference_examples"] == "succeeded"
    path = result.inputs.output_dir / result.execution_id / "execution_manifest.json"
    assert Manifest.model_validate_json(path.read_bytes()).model_dump(mode="json") == (
        result.model_dump(mode="json")
    )
    assert all(
        stage.duration_seconds is not None and stage.duration_seconds >= 0
        for stage in result.stages
    )
    by_name = {stage.name: stage for stage in result.stages}
    assert by_name["gaps"].details["assessment_context"] == "h1_reviewed_aggregate"
    assert by_name["reference_examples"].details["evidence_context"] == "synthetic"


def test_verified_reuse(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    def unavailable(_: Settings) -> None:
        raise DatabaseCheckError("Synthetic test target unavailable.")

    monkeypatch.setattr("tcg_intelligence.pipeline.runner.open_business_database", unavailable)
    initial = run_pipeline(synthetic(intent="apply", target_database=TARGET), settings)
    stages = _stages(initial)
    assert initial.outcome == "failed"
    assert stages["profiling"] == stages["normalization"] == "succeeded", [
        (stage.name, stage.reason) for stage in initial.stages if stage.reason
    ]
    assert stages["schema"] == "failed"
    assert stages["ingestion"] == stages["read_back"] == stages["metric_validation"] == "skipped"
    assert stages["registry"] == stages["gaps"] == "succeeded"
    arguments = synthetic(target_database=TARGET, reuse_from=initial.execution_id)
    replay = run_pipeline(arguments, settings)
    assert replay.outcome == "succeeded"
    assert _stages(replay)["profiling"] == _stages(replay)["normalization"] == "reused"
    reusable = next(item for item in replay.stages if item.name == "normalization")
    initial_ref = next(item for item in initial.stages if item.name == "normalization")
    assert reusable.details == initial_ref.details

    profile = next(item for item in initial.stages if item.name == "profiling").details[
        "artifacts"
    ][0]
    directory = (
        initial.inputs.output_dir
        / initial.execution_id
        / "synthetic_interim"
        / profile["acquisition_id"]
        / "profiling"
        / profile["profile_id"]
    )
    (directory / "profiling_summary.json").write_text("{}", encoding="utf-8")
    rejected = run_pipeline(arguments, settings)
    assert rejected.outcome == "failed"
    assert _stages(rejected)["profiling"] == "failed"
    assert _stages(rejected)["registry"] == "succeeded"


def test_h1_stays_blocked_even_in_local_portfolio_research(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = settings.model_copy(update={"data_use_policy": "real_local_research"})

    def unexpected(_: Settings) -> None:
        pytest.fail("A retention-blocked execution tried to contact MongoDB.")

    monkeypatch.setattr("tcg_intelligence.pipeline.runner.open_business_database", unexpected)
    result = run_pipeline(
        synthetic(
            mode="authorized-ingestion",
            evidence_context="h1",
            intent="apply",
            run_id="20261210T142049Z-f8e714e7",
            normalization_id="20261211T141902Z-9fb76d59",
            target_database="tcg_intelligence",
        ),
        settings,
    )
    stages = _stages(result)
    assert stages["source"] == "failed"
    assert stages["access"] == stages["schema"] == stages["ingestion"] == "blocked"
    assert stages["read_back"] == stages["observations"] == "blocked"
    assert stages["reference_examples"] == "skipped" and stages["registry"] == "succeeded"
    assert (
        next(item for item in result.stages if item.name == "access").details["decision"]
        == "retention_unverified"
    )


def test_existing_target_requires_exact_workflow_binding() -> None:
    main = MagicMock()
    main.name = "tcg_intelligence"
    target = main.client.__getitem__.return_value
    target.list_collection_names.return_value = ["project_metadata", "tournaments"]
    target.project_metadata.find_one.return_value = {
        "_id": "test-owner",
        "project_name": "tcg-intelligence",
        "purpose": "synthetic-ingestion-validation",
        "pipeline_workspace_id": "prior",
    }
    assert synthetic_target(main, TARGET, "prior", reuse=True) is target
    with pytest.raises(DatabaseCheckError, match="different or unverified"):
        synthetic_target(main, TARGET, "another", reuse=True)
    with pytest.raises(DatabaseCheckError, match="different or unverified"):
        synthetic_target(main, TARGET, "prior", reuse=False)
    with pytest.raises(DatabaseCheckError, match="outside"):
        synthetic_target(main, "tcg_intelligence", "prior", reuse=True)
