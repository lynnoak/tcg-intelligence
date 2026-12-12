"""Explicit pipeline inputs and timed stage results."""

from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from tcg_intelligence.storage.artifact_reader import Document

type Mode = Literal["synthetic", "local-analysis", "authorized-ingestion"]
type Status = Literal["pending", "running", "succeeded", "reused", "skipped", "blocked", "failed"]
type Outcome = Literal["succeeded", "blocked", "failed"]


class Inputs(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    mode: Mode
    intent: Literal["dry-run", "apply"]
    provider: Literal["limitless_play"] = "limitless_play"
    game: Literal["PTCG"] = "PTCG"
    evidence_context: Literal["synthetic", "h1"]
    output_dir: Path
    run_id: str | None = None
    normalization_id: str | None = None
    profile_id: str | None = None
    target_database: str | None = None
    reuse_from: str | None = None
    interrupt: bool = False


class Stage(BaseModel):
    name: str
    dependencies: tuple[str, ...]
    status: Status = "pending"
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration_seconds: float | None = None
    reason: str | None = None
    details: Document = {}


class Manifest(BaseModel):
    schema_version: Literal[1] = 1
    execution_id: str
    configuration_sha256: str
    implementation_versions: dict[str, str | int]
    inputs: Inputs
    started_at: datetime
    finished_at: datetime | None = None
    outcome: Outcome | None = None
    stages: list[Stage] = []
