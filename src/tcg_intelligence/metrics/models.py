"""Typed portable definitions, readiness and deterministic result metadata."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Canonical(Contract):
    id: str
    name: str
    domain: str
    family: str
    priority: Literal["P0", "P1", "P2", "P3"]
    original_readiness: Literal[
        "AVAILABLE", "PARTIAL", "UNVERIFIED", "EXTERNAL_REQUIRED", "ACCESS_BLOCKED", "NOT_FEASIBLE"
    ]
    implementation: Literal["PLANNED", "IN_PROGRESS", "IMPLEMENTED", "VALIDATED", "DEFERRED"]
    reference: str
    definition: str
    question: str
    calculation_text: str
    shared_rules: str
    family_rules: str
    use_cases: list[str]
    bundles: list[str]
    formula_dependencies: list[str]


class FieldMapping(Contract):
    path: str
    json_type: str
    bson_types: list[str]
    nullable: bool
    omittable: bool
    required: bool
    h1_state: Literal["observed", "partial", "unobserved", "semantically_unverified", "unmeasured"]


class Dependency(Contract):
    id: str
    kind: Literal["external", "proposed", "access", "semantic", "coverage"]
    action: str


class Readiness(Contract):
    structural: Literal["mapped", "incomplete"]
    semantic: Literal["supported", "unverified"]
    coverage: Literal["bounded_sample", "partial", "insufficient"]
    analytical: Literal["exploratory", "blocked"]
    access: Literal[
        "h1_local_analysis_only", "additional_permission_required", "external_source_required"
    ]
    real_database: Literal["retention_blocked", "external_source_required"]
    validation: Literal["definition_reconciled", "synthetic_reference_tested"]


class MvpContract(Contract):
    grain: str
    numerator: str
    denominator: str | None
    unit: str
    dimensions: list[str]
    filters: list[str]
    window: str
    question: str
    dashboard_use: str
    validation_plan: str
    reference_example: str | None = None


class Metric(Contract):
    canonical: Canonical
    effective_bundles: list[str]
    fields: list[FieldMapping]
    required_entities: list[str]
    relationships: list[str]
    source_evidence: list[str]
    requirements: list[Dependency]
    blockers: list[str]
    review_issues: list[str]
    eligibility: dict[str, str]
    readiness: Readiness
    mvp: MvpContract | None


class Registry(Contract):
    schema_version: Literal[1]
    mapping_version: str
    source_hashes: dict[str, str]
    evidence_context: str
    metrics: list[Metric]

    @model_validator(mode="after")
    def unique_ids(self) -> "Registry":
        ids = [metric.canonical.id for metric in self.metrics]
        if len(ids) != len(set(ids)) or len(ids) != 148:
            raise ValueError("The registry must contain exactly 148 unique canonical IDs.")
        return self


class Result(Contract):
    metric_id: str
    cohort: str
    dimensions: dict[str, str]
    filters: dict[str, str]
    numerator: int | float | None
    denominator: int | None
    value: int | float | None
    unit: str
    status: Literal[
        "available",
        "empty_cohort",
        "zero_denominator",
        "missing_data",
        "unsupported_dimension",
        "access_restricted",
        "unimplemented",
    ]
    coverage: dict[str, int]
    evidence: list[str]
    warnings: list[str]

    @model_validator(mode="after")
    def value_matches_status(self) -> "Result":
        if (self.status == "available") != (self.value is not None):
            raise ValueError("Only available results may carry a value.")
        return self
