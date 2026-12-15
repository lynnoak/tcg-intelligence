"""Orchestrate the fixed pipeline stages using existing project services."""

import re
from collections.abc import Callable
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from pymongo.errors import PyMongoError

from tcg_intelligence.adapters.limitless import RUN_ID_PATTERN, SnapshotError, load_acquisition
from tcg_intelligence.adapters.limitless_profiling import profile_acquisition
from tcg_intelligence.config import Settings
from tcg_intelligence.metrics.examples import EXPECTED, python_reference
from tcg_intelligence.metrics.registry import (
    MAPPING_VERSION,
    build_registry,
    summarize,
    write_json,
    write_reports,
)
from tcg_intelligence.metrics.synthetic_validation import (
    validate_selected_examples,
    write_metric_fixture,
)
from tcg_intelligence.models.common import NORMALIZATION_VERSION, SCHEMA_VERSION
from tcg_intelligence.normalization.workflow import write_normalization
from tcg_intelligence.storage import ingestion
from tcg_intelligence.storage.artifact_reader import (
    STORAGE_VERSION,
    ArtifactError,
    Document,
    read_artifacts,
)
from tcg_intelligence.storage.business_target import open_business_database
from tcg_intelligence.storage.collections import initialize_schema
from tcg_intelligence.storage.local_mongodb import DATABASE
from tcg_intelligence.storage.mongodb import DatabaseCheckError, safe_diagnostic
from tcg_intelligence.storage.retention import limitless_retention_block

from .evidence import (
    PROFILE_CONTRACT,
    normalized_summary,
    profile_summary,
    sha256,
    source_summary,
    verify_file,
)
from .models import Inputs, Manifest, Stage, Status
from .synthetic import (
    TARGET_PATTERN,
    cohort_examples,
    ingest_examples,
    main_counts,
    synthetic_target,
)

H1_RUN = "20261210T142049Z-f8e714e7"
VERSION = "pipeline/1"
VERSIONS = {
    "pipeline": VERSION,
    "profile": PROFILE_CONTRACT,
    "normalization": NORMALIZATION_VERSION,
    "entity_schema": SCHEMA_VERSION,
    "storage": STORAGE_VERSION,
    "registry_schema": 1,
    "technical_mapping": MAPPING_VERSION,
    "synthetic_fixture": 1,
}
STAGES = {
    "inputs": (),
    "source": ("inputs",),
    "profiling": ("source",),
    "normalization": ("source",),
    "access": ("inputs",),
    "schema": ("normalization", "access"),
    "ingestion": ("schema", "normalization"),
    "read_back": ("ingestion",),
    "observations": ("read_back",),
    "registry": ("inputs",),
    "gaps": ("registry",),
    "reference_examples": ("registry",),
    "metric_validation": ("observations", "reference_examples"),
    "report": ("inputs",),
}
READY = {"succeeded", "reused"}


class ConfigurationError(ValueError):
    """The pipeline input combination or destination is invalid."""


def validate_inputs(inputs: Inputs, settings: Settings) -> Inputs:
    """Check all mode combinations before writing files or opening the server."""
    identifiers = (inputs.run_id, inputs.normalization_id, inputs.profile_id, inputs.reuse_from)
    if any(value is not None and not re.fullmatch(RUN_ID_PATTERN, value) for value in identifiers):
        raise ConfigurationError("Use archive execution IDs in the documented format.")
    if inputs.mode == "synthetic":
        if inputs.evidence_context != "synthetic" or any(identifiers[:3]):
            raise ConfigurationError(
                "Synthetic mode generates its own source and requires synthetic context."
            )
        if inputs.target_database is not None and not re.fullmatch(
            TARGET_PATTERN, inputs.target_database
        ):
            raise ConfigurationError(
                "Synthetic targets must use the dedicated synthetic database namespace."
            )
        if inputs.intent == "apply" and not inputs.target_database:
            raise ConfigurationError(
                "Synthetic apply requires an explicit synthetic database name."
            )
        if inputs.interrupt and (inputs.intent != "apply" or inputs.reuse_from is not None):
            raise ConfigurationError("The interruption demo requires a fresh synthetic apply.")
    else:
        if (
            inputs.evidence_context != "h1"
            or inputs.run_id != H1_RUN
            or inputs.normalization_id is None
            or inputs.reuse_from
            or inputs.interrupt
        ):
            raise ConfigurationError(
                "Real modes require the reviewed H1 acquisition and a named normalization."
            )
        if inputs.mode == "local-analysis" and inputs.target_database is not None:
            raise ConfigurationError("Local analysis has no database target.")
        if inputs.mode == "authorized-ingestion" and inputs.target_database != DATABASE:
            raise ConfigurationError(
                "Authorized ingestion requires the dedicated project database name."
            )
        if any(
            root.resolve() != root or not root.is_relative_to(settings.project_root / "data")
            for root in (settings.raw_data_dir, settings.interim_data_dir)
        ):
            raise ConfigurationError("H1 archives must be in the local project data tree.")
    output = settings.project_root / inputs.output_dir
    allowed = settings.project_root / "data" / "processed"
    if (
        output.resolve() != output
        or not output.is_relative_to(allowed)
        or output == allowed
        or any(
            output.is_relative_to(root) or root.is_relative_to(output)
            for root in (settings.raw_data_dir, settings.interim_data_dir)
        )
    ):
        raise ConfigurationError(
            "Use a non-redirected output directory under project data/processed."
        )
    return inputs.model_copy(update={"output_dir": output})


class Execution:
    """Maintain a timed manifest for one execution of the fixed stage list."""

    def __init__(self, inputs: Inputs, directory: Path, execution_id: str) -> None:
        self.directory = directory
        configuration = inputs.model_dump_json()
        self.manifest = Manifest(
            execution_id=execution_id,
            inputs=inputs,
            started_at=datetime.now(UTC),
            configuration_sha256=sha256(configuration.encode("utf-8")),
            implementation_versions=VERSIONS,
            stages=[
                Stage(
                    name=name,
                    dependencies=(*deps, "profiling")
                    if name == "schema" and inputs.mode == "synthetic"
                    else deps,
                )
                for name, deps in STAGES.items()
            ],
        )
        self.lookup = {stage.name: stage for stage in self.manifest.stages}
        self.checkpoint()

    def checkpoint(self) -> None:
        """Atomically replace this execution's private manifest."""
        temporary = self.directory / ".execution_manifest.tmp"
        write_json(temporary, self.manifest.model_dump(mode="json"))
        temporary.replace(self.directory / "execution_manifest.json")

    def mark(
        self, name: str, status: Status, reason: str | None = None, details: Document | None = None
    ) -> None:
        """Complete a stage and keep its reason and timing."""
        stage = self.lookup[name]
        now = datetime.now(UTC)
        stage.started_at = stage.started_at or now
        stage.finished_at = now
        stage.duration_seconds = (now - stage.started_at).total_seconds()
        stage.status = status
        stage.reason = reason
        if details is not None:
            stage.details = details
        self.checkpoint()

    def perform(
        self,
        name: str,
        action: Callable[[], Document],
        *,
        reused: bool = False,
        failed_reason: str | None = None,
    ) -> None:
        """Execute only after required dependencies have succeeded or been reused."""
        stage = self.lookup[name]
        missing = [key for key in stage.dependencies if self.lookup[key].status not in READY]
        if missing:
            status = (
                "blocked"
                if any(self.lookup[key].status == "blocked" for key in missing)
                else "skipped"
            )
            self.mark(
                name,
                status,
                "Unsatisfied dependencies: "
                + ", ".join(f"{key} ({self.lookup[key].status})" for key in missing),
            )
            return
        stage.status = "running"
        stage.started_at = datetime.now(UTC)
        self.checkpoint()
        try:
            details = action()
        except (DatabaseCheckError, PyMongoError) as error:
            self.mark(name, "failed", safe_diagnostic(error))
        except (ArtifactError, SnapshotError) as error:
            self.mark(name, "failed", str(error))
        except (ValueError, KeyError, TypeError, OSError) as error:
            self.mark(
                name, "failed", f"{name} verification or execution failed ({type(error).__name__})."
            )
        else:
            self.mark(
                name,
                "failed" if failed_reason else "reused" if reused else "succeeded",
                failed_reason,
                details,
            )

    def finish(self) -> Manifest:
        """Record a terminal outcome and write a final artifact summary."""
        status = {stage.status for stage in self.manifest.stages}
        self.manifest.outcome = (
            "failed" if "failed" in status else "blocked" if "blocked" in status else "succeeded"
        )
        self.manifest.finished_at = datetime.now(UTC)
        self.checkpoint()
        return self.manifest


def _prior(inputs: Inputs) -> Manifest | None:
    if inputs.reuse_from is None:
        return None
    path = inputs.output_dir / inputs.reuse_from / "execution_manifest.json"
    previous = Manifest.model_validate_json(verify_file(path))
    if (
        previous.execution_id != inputs.reuse_from
        or previous.implementation_versions != VERSIONS
        or previous.inputs.mode != "synthetic"
        or previous.inputs.evidence_context != "synthetic"
        or previous.inputs.target_database != inputs.target_database
        or previous.inputs.output_dir != inputs.output_dir
        or previous.inputs.intent != "apply"
    ):
        raise ValueError("The requested reuse manifest has an incompatible execution context.")
    return previous


def run_pipeline(inputs: Inputs, settings: Settings) -> Manifest:
    """Execute one pipeline within the requested source and write scope."""
    inputs = validate_inputs(inputs, settings)
    execution_id = f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}"
    directory = inputs.output_dir / execution_id
    directory.mkdir(parents=True, exist_ok=False)
    execution = Execution(inputs, directory, execution_id)
    shared: Document = {}
    synthetic = inputs.mode == "synthetic"
    dry = inputs.intent == "dry-run"

    def prepare() -> Document:
        previous = _prior(inputs)
        cache = {stage.name: stage for stage in previous.stages} if previous else {}
        workspace_id = execution_id
        for key in ("profiling", "normalization"):
            if previous and (key not in cache or cache[key].status not in READY):
                raise ValueError(
                    "Reuse requires complete verified profiling and normalization stages."
                )
        if previous:
            workspace_id = cache["normalization"].details["workspace_id"]
            if (
                not re.fullmatch(RUN_ID_PATTERN, workspace_id)
                or cache["profiling"].details["workspace_id"] != workspace_id
            ):
                raise ValueError("The reuse workspace identity is invalid.")
        shared.update(cache=cache, workspace_id=workspace_id)
        return {
            "workspace_id": workspace_id,
            "scope": inputs.evidence_context,
            "reuse_from": inputs.reuse_from,
        }

    def sources() -> Document:
        raw = directory / "synthetic_raw" if synthetic else settings.raw_data_dir / "limitless"
        runs = (
            [write_metric_fixture(raw, day) for day in (1, 2, 3)] if synthetic else [inputs.run_id]
        )
        acquisitions = [load_acquisition(raw, run) for run in runs]
        if any(acquisition.game != inputs.game for acquisition in acquisitions):
            raise ValueError("The stored game does not match the requested game.")
        shared.update(raw=raw, acquisitions=acquisitions)
        return {
            "evidence_context": inputs.evidence_context,
            "acquisitions": list(map(source_summary, acquisitions)),
        }

    def interim() -> Path:
        return (
            inputs.output_dir / shared["workspace_id"] / "synthetic_interim"
            if synthetic
            else settings.interim_data_dir / "limitless"
        )

    def profiling() -> Document:
        artifacts = []
        cache = shared["cache"].get("profiling")
        for index, acquisition in enumerate(shared["acquisitions"]):
            if cache:
                artifact = cache.details["artifacts"][index]
                profile_id = artifact["profile_id"]
                expected = artifact["manifest_sha256"]
            else:
                expected = None
                profile_id = (
                    profile_acquisition(shared["raw"], interim(), acquisition.run_id).name
                    if synthetic
                    else inputs.profile_id
                )
            artifacts.append(
                profile_summary(interim(), acquisition, profile_id, expected_hash=expected)
            )
        return {"workspace_id": shared["workspace_id"], "artifacts": artifacts}

    def normalization() -> Document:
        batches = []
        cache = shared["cache"].get("normalization")
        for index, acquisition in enumerate(shared["acquisitions"]):
            if cache:
                artifact = cache.details["artifacts"][index]
                chosen = artifact["normalization_id"]
            else:
                chosen = (
                    write_normalization(shared["raw"], interim(), acquisition.run_id).name
                    if synthetic
                    else inputs.normalization_id
                )
            batch = read_artifacts(shared["raw"], interim(), acquisition.run_id, chosen)
            if (
                batch.provider != inputs.provider
                or batch.evidence["source_manifest_sha256"] != acquisition.manifest_sha256
            ):
                raise ValueError("Normalized evidence does not match the selected source.")
            if cache and normalized_summary(batch) != artifact:
                raise ValueError("Cached normalization evidence changed.")
            batches.append(batch)
        shared["batches"] = batches
        return {
            "workspace_id": shared["workspace_id"],
            "artifacts": list(map(normalized_summary, batches)),
        }

    def registry() -> Document:
        registry, evidence = build_registry(settings.project_root)
        shared.update(registry=registry, registry_evidence=evidence)
        path = directory / "registry" / "registry.json"
        write_json(path, registry.model_dump(mode="json"))
        return {
            "metrics": len(registry.metrics),
            "mvp": sum(item.mvp is not None for item in registry.metrics),
            "assessment_context": "h1",
            "artifact": "registry/registry.json",
            "sha256": sha256(verify_file(path)),
        }

    def gaps() -> Document:
        output = directory / "registry"
        write_reports(shared["registry"], shared["registry_evidence"], output)
        counts = summarize(shared["registry"])["h1_blocker_counts"]
        return {
            "assessment_context": "h1_reviewed_aggregate",
            "counts": counts,
            "artifacts": {
                f"registry/{path.name}": sha256(verify_file(path))
                for path in sorted(output.iterdir())
            },
        }

    def references() -> Document:
        actual = python_reference()
        if actual != EXPECTED:
            raise ValueError("Synthetic Python examples differ from the expected contract.")
        return {
            "evidence_context": "synthetic",
            "expected": EXPECTED,
            "actual": actual,
            "validated": len(actual),
        }

    execution.perform("inputs", prepare)
    execution.perform("source", sources)
    if (synthetic and (not dry or inputs.reuse_from)) or inputs.profile_id:
        execution.perform(
            "profiling", profiling, reused=not synthetic or inputs.reuse_from is not None
        )
    else:
        execution.mark(
            "profiling", "skipped", "No named profile to verify; no profile generates in this mode."
        )
    if not synthetic or not dry or inputs.reuse_from:
        execution.perform(
            "normalization", normalization, reused=not synthetic or inputs.reuse_from is not None
        )
    else:
        execution.mark(
            "normalization",
            "skipped",
            "Synthetic dry-run plans new normalization without writing it.",
        )
    if inputs.mode == "authorized-ingestion":
        execution.mark(
            "access",
            "blocked",
            limitless_retention_block(settings.data_use_policy),
            {"decision": "retention_unverified"},
        )
    else:
        execution.mark(
            "access",
            "succeeded",
            details={
                "decision": "isolated_synthetic_only"
                if synthetic
                else "bounded_h1_offline_inspection_only",
                "real_database_writes_permitted": False,
            },
        )

    with ExitStack() as stack:

        def schema() -> Document:
            main = stack.enter_context(open_business_database(settings))
            shared.update(main=main, before=main_counts(main))
            target = synthetic_target(
                main,
                inputs.target_database,
                shared["workspace_id"],
                reuse=inputs.reuse_from is not None,
            )
            shared["target"] = target
            return {"target": target.name, **initialize_schema(target)}

        def load() -> Document:
            target = shared["target"]
            before = main_counts(target)
            result = ingest_examples(target, shared["batches"], interrupt=inputs.interrupt)
            result.update(physical_before=before, physical_after=main_counts(target))
            return result

        def verify() -> Document:
            target = shared["target"]
            reports = [ingestion.verify_batch(target, batch) for batch in shared["batches"][:2]]
            return {"published_batches": reports}

        def observations() -> Document:
            groups, report = cohort_examples(shared["target"], shared["batches"])
            shared["groups"] = groups
            return report

        def metrics() -> Document:
            report = validate_selected_examples(shared["target"], shared["groups"])
            path = directory / "synthetic_metrics.json"
            write_json(path, report)
            return {
                "evidence_context": "synthetic",
                "validated": len(report["actual"]),
                "actual": report["actual"],
                "artifact": path.name,
                "sha256": sha256(verify_file(path)),
            }

        actions = (
            ("schema", schema),
            ("ingestion", load),
            ("read_back", verify),
            ("observations", observations),
        )
        for name, action in actions:
            if inputs.mode == "local-analysis" or synthetic and dry:
                execution.mark(
                    name, "skipped", "Execution scope does not permit database operations."
                )
            else:
                execution.perform(
                    name,
                    action,
                    failed_reason="Controlled synthetic interruption before publication."
                    if name == "ingestion" and inputs.interrupt
                    else None,
                )
        execution.perform("registry", registry)
        execution.perform("gaps", gaps)
        if synthetic:
            execution.perform("reference_examples", references)
        else:
            execution.mark(
                "reference_examples", "skipped", "Synthetic examples do not verify real H1 data."
            )
        execution.perform("metric_validation", metrics)

        def report() -> Document:
            if "main" in shared and main_counts(shared["main"]) != shared["before"]:
                raise DatabaseCheckError("The main database inventory or counts changed.")
            return {
                "main_unchanged": True if "main" in shared else None,
                "main_counts": shared.get("before"),
                "database_contact": "main" in shared,
                "write_intent": inputs.intent,
                "evidence_context": inputs.evidence_context,
            }

        execution.perform("report", report)
    return execution.finish()
