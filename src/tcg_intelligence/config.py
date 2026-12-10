"""Application settings and portable data paths."""

from pathlib import Path

from pydantic import Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Load settings from TCG_ environment variables and an optional .env file."""

    model_config = SettingsConfigDict(env_prefix="TCG_", env_file=".env", extra="ignore")

    project_root: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2])
    raw_data_dir: Path = Path("data/raw")
    interim_data_dir: Path = Path("data/interim")
    processed_data_dir: Path = Path("data/processed")
    sample_data_dir: Path = Path("data/sample")
    http_timeout: float = Field(default=30.0, gt=0)
    http_user_agent: str = "tcg-intelligence/0.1 (research; contact pending)"
    logging_level: str = "INFO"

    @field_validator("project_root")
    @classmethod
    def resolve_root(cls, value: Path) -> Path:
        return value.expanduser().resolve()

    @field_validator("raw_data_dir", "interim_data_dir", "processed_data_dir", "sample_data_dir")
    @classmethod
    def resolve_data_dir(cls, value: Path, info: ValidationInfo) -> Path:
        return (info.data["project_root"] / value.expanduser()).resolve()
