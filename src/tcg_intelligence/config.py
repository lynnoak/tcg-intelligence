"""Application settings and portable data paths."""

import re
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Load project and MongoDB environment settings and an optional .env file."""

    model_config = SettingsConfigDict(
        env_prefix="TCG_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    project_root: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2])
    raw_data_dir: Path = Path("data/raw")
    interim_data_dir: Path = Path("data/interim")
    processed_data_dir: Path = Path("data/processed")
    sample_data_dir: Path = Path("data/sample")
    http_timeout: float = Field(default=30.0, gt=0)
    http_user_agent: str = "tcg-intelligence/0.1 (research; contact pending)"
    data_use_policy: Literal[
        "synthetic", "real_local_research", "real_public", "real_commercial"
    ] = "synthetic"
    logging_level: str = "INFO"
    mongodb_uri: SecretStr = Field(
        default=SecretStr("mongodb://127.0.0.1:27018/"), validation_alias="MONGODB_URI"
    )
    mongodb_database: str = Field(default="tcg_intelligence", validation_alias="MONGODB_DATABASE")
    mongodb_app_name: str = Field(default="tcg-intelligence", validation_alias="MONGODB_APP_NAME")
    mongodb_connect_timeout_ms: int = Field(
        default=5000, gt=0, validation_alias="MONGODB_CONNECT_TIMEOUT_MS"
    )
    mongodb_server_selection_timeout_ms: int = Field(
        default=5000, gt=0, validation_alias="MONGODB_SERVER_SELECTION_TIMEOUT_MS"
    )

    @field_validator("mongodb_uri")
    @classmethod
    def validate_mongodb_uri(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith(("mongodb://", "mongodb+srv://")):
            raise ValueError("MongoDB URI must use the mongodb or mongodb+srv scheme")
        return value

    @field_validator("mongodb_database")
    @classmethod
    def validate_mongodb_database(cls, value: str) -> str:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,63}", value):
            raise ValueError("MongoDB database names require 1 to 63 ASCII letters, digits, or _-")
        return value

    @field_validator("mongodb_app_name")
    @classmethod
    def validate_mongodb_app_name(cls, value: str) -> str:
        if not value.strip() or len(value.encode("utf-8")) > 128 or "\x00" in value:
            raise ValueError("MongoDB application name must contain 1 to 128 valid UTF-8 bytes")
        return value

    @field_validator("project_root")
    @classmethod
    def resolve_root(cls, value: Path) -> Path:
        return value.expanduser().resolve()

    @field_validator("raw_data_dir", "interim_data_dir", "processed_data_dir", "sample_data_dir")
    @classmethod
    def resolve_data_dir(cls, value: Path, info: ValidationInfo) -> Path:
        return (info.data["project_root"] / value.expanduser()).resolve()
