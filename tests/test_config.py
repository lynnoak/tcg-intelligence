"""Test settings defaults and environment overrides."""

from pathlib import Path

from pytest import MonkeyPatch

from tcg_intelligence.config import Settings


def test_defaults_resolve_data_paths(tmp_path: Path) -> None:
    settings = Settings(project_root=tmp_path, _env_file=None)
    assert settings.raw_data_dir == tmp_path / "data" / "raw"
    assert settings.interim_data_dir == tmp_path / "data" / "interim"
    assert settings.processed_data_dir == tmp_path / "data" / "processed"
    assert settings.sample_data_dir == tmp_path / "data" / "sample"
    assert settings.http_timeout == 30


def test_environment_overrides(monkeypatch: MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TCG_PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("TCG_RAW_DATA_DIR", "custom/raw")
    monkeypatch.setenv("TCG_HTTP_TIMEOUT", "12")
    settings = Settings(_env_file=None)
    assert settings.project_root == tmp_path
    assert settings.raw_data_dir == tmp_path / "custom" / "raw"
    assert settings.http_timeout == 12
