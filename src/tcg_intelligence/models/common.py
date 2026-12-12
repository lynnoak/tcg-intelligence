"""Identity, processing metadata and portable serialization."""

import hashlib
import json
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

SCHEMA_VERSION = 1
NORMALIZATION_VERSION = "limitless-normalization/1"
BSON_INT_MAX = 2**63 - 1
type Count = Annotated[int, Field(ge=0, le=BSON_INT_MAX)]
type PositiveCount = Annotated[int, Field(gt=0, le=BSON_INT_MAX)]
type Text = Annotated[str, StringConstraints(min_length=1)]
type Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
type Disposition = Literal["accepted", "accepted_with_warnings", "quarantined", "rejected"]


def _utc(value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise ValueError("A timezone-aware timestamp is required.")
    return value.astimezone(UTC)


type UtcDatetime = Annotated[datetime, AfterValidator(_utc)]


def _relative(value: str) -> str:
    if ":" in value or "\\" in value or any(part in {"", ".", ".."} for part in value.split("/")):
        raise ValueError("A portable relative snapshot path is required.")
    return value


def identity(kind: str, *components: str | int) -> str:
    """Hash a versioned, typed tuple without ambiguous delimiters."""
    data = json.dumps([1, kind, *components], separators=(",", ":"), ensure_ascii=True)
    return f"{kind}:v1:{hashlib.sha256(data.encode('ascii')).hexdigest()}"


class Contract(BaseModel):
    """Strict normalized data with explicit omission of unset values."""

    model_config = ConfigDict(
        strict=True, extra="forbid", frozen=True, populate_by_name=True, hide_input_in_errors=True
    )

    def json_record(self) -> dict[str, Any]:
        """Return JSON-native values while preserving explicit nulls."""
        return self.model_dump(mode="json", by_alias=True, exclude_unset=True)

    def bson_document(self) -> dict[str, Any]:
        """Return Python dictionaries and native aware UTC datetimes for BSON encoding."""
        return self.model_dump(mode="python", by_alias=True, exclude_unset=True)


class SourceEvidence(Contract):
    provider: Text
    game: Text
    acquisition_run_id: Text
    snapshot_observation_id: Digest
    endpoint: Text
    snapshot_path: Annotated[str, AfterValidator(_relative)]
    sha256: Digest
    pointer: Annotated[str, StringConstraints(pattern=r"^(?:/(?:[^~]|~[01])*)?$")]
    acquired_at: UtcDatetime


class Processing(Contract):
    schema_version: PositiveCount
    normalization_version: Text
    processed_at: UtcDatetime


class Entity(Contract):
    id: Text = Field(alias="_id")
    provider: Text
    game: Text
    lineage: SourceEvidence
    processing: Processing
    disposition: Disposition

    @property
    def storage_eligible(self) -> bool:
        return self.disposition in {"accepted", "accepted_with_warnings"}


class TournamentObservation(Contract):
    id: Text
    tournament_id: Text
    detail: SourceEvidence
    standings: SourceEvidence
    listing: SourceEvidence


class ValidationIssue(Contract):
    code: Text
    severity: Literal["info", "warning", "error", "critical"]
    entity: Text
    observation_id: Text
    source_path: str
    lineage: SourceEvidence
    comparison: SourceEvidence | None = None
    explanation: Text
    stage: Literal["mapping", "domain", "integrity"]
    disposition: Disposition
