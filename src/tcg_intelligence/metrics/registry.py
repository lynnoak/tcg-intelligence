"""Build the portable registry and reproducible evidence-scoped gap reports."""

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from .catalog import read_catalog
from .models import Canonical, Metric, MvpContract, Readiness, Registry
from .requirements import BUNDLE_DEPS, EXTRA_DEPS, REVIEW, dependency, mapped_fields

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "data" / "processed" / "kpi_registry"
CONFIG = ROOT / "configs" / "metrics"
MAPPING_VERSION = "technical-crosswalk/1"
PROTOTYPES = {"B1-001", "B1-002", "C1-001", "C1-002", "C2-001", "C2-002", "C8-001"}


def write_json(path: Path, value: object) -> None:
    """Write deterministic UTF-8 JSON with a trailing newline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _scope(metric: Canonical, catalog: dict[str, Canonical]) -> tuple[set[str], set[str]]:
    bundles = set()
    required = set()
    pending = [metric.id]
    seen = set()
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        entry = catalog[key]
        bundles.update(entry.bundles)
        required.update(EXTRA_DEPS.get(key, ()))
        if key in REVIEW and key != "C8-001":
            required.add("definition_review")
        references = entry.formula_dependencies
        if key in {"C4-003", "C4-004"}:
            references = [ref for ref in references if ref != "C4-002"]
        pending.extend(references)
    for bundle in bundles:
        required.update(BUNDLE_DEPS.get(bundle, ()))
    if metric.id == "C8-001":
        required.discard("completion")
    return bundles, required


def _entry(
    metric: Canonical, catalog: dict[str, Canonical], mvp: MvpContract | None, evidence: dict
) -> Metric:
    bundles, blockers = _scope(metric, catalog)
    requirements = set(blockers)
    if "T" in bundles:
        requirements.add("real_db_retention")
    if "D" in bundles:
        requirements.add("deck_scope")
    if "S" in bundles:
        requirements.add("archetype_comparability")
    fields = mapped_fields(bundles, metric.id)
    data = [dependency(item) for item in sorted(requirements)]
    external = any(item.kind == "external" for item in data)
    data_rights = {"commercial_data", "player_permission"} & blockers
    completion = "completion" in blockers
    joins = []
    if "T" in bundles:
        joins.append("Succeeded ingestion batch → verified group → embedded tournament snapshot.")
    if "S" in bundles or "D" in bundles or "J" in bundles:
        joins.append("Selected group → standings by observation_group_id.")
    if "D" in bundles and metric.id != "C8-001":
        joins.extend(
            [
                "Standing → deck by standing_id, within its observation group.",
                "Deck → entries by deck_id, within its observation group.",
            ]
        )
    if "K" in bundles and metric.id not in {"C2-001", "C2-002"}:
        joins.append(
            "Entry → provider/game source printing by source_printing_id, where identity applies."
        )
    issues = [REVIEW[metric.id]] if metric.id in REVIEW else []
    if metric.id in {"C4-003", "C4-004"}:
        issues.append(
            "Minimum playable basis additionally requires gameplay equivalence and legality dates."
        )
    if "S" in bundles:
        issues.append(
            "Use provider-scoped observed archetypes within compatible format; cross-scope taxonomy is unverified."
        )
    if "D" in bundles:
        issues.append(
            "H1 has 446/446 online and 0/33 in-person decklists. The missingness mechanism is unknown."
        )
    return Metric(
        canonical=metric,
        effective_bundles=sorted(bundles),
        fields=fields,
        required_entities=sorted({field.path.split(".")[0] for field in fields if field.required}),
        relationships=joins,
        source_evidence=evidence["references"]
        if "T" in bundles
        else [
            "docs/business/metric_data_requirements.md",
            "docs/data_sources/limitless_data_quality.md",
        ],
        requirements=data,
        blockers=sorted(blockers),
        review_issues=issues,
        eligibility={
            "tournament": "Verified completed events with valid and unambiguous rank where applicable."
            if completion
            else "Observed events within declared scope, where the canonical definition permits.",
            "observation": "One verified group from a succeeded batch per tournament; explicit acquisition, group or as-of supported."
            if "T" in bundles
            else "Use the external dataset observation grain and as-of policy.",
            "deck": "Available structurally valid composition-qualified decks for composition; show cohort coverage."
            if "D" in bundles and metric.id != "C8-001"
            else "Keep all eligible standing rows, including missing lists."
            if metric.id == "C8-001"
            else "Not applicable.",
            "card": "Valid quantities and scoped source identities or verified canonical mapping as specified."
            if "K" in bundles or "D" in bundles and metric.id != "C8-001"
            else "Not applicable.",
            "format_game": "Use compatible game, format and provider strata; the observed H1 game is Pokémon TCG.",
            "coverage": "Disclose eligible and excluded units by scope. Thresholds require approval.",
            "missing": "Preserve unknown and null; only verified absence contributes zero.",
            "zero_denominator": "Undefined. Return a null value and explicit status.",
            "identity": "Use scope-specific keys. Stable player, gameplay and canonical printing identities require separate evidence.",
            "time": "Comparable historical periods and censoring where required."
            if "H" in bundles
            else "Declare a scoped window or as-of timestamp when the canonical calculation requires it.",
            "formula": metric.reference,
        },
        readiness=Readiness(
            structural="incomplete"
            if any(item.kind in {"external", "proposed"} for item in data)
            else "mapped",
            semantic="unverified"
            if any(item.kind == "semantic" for item in data if item.id in blockers)
            else "supported",
            coverage="insufficient"
            if blockers - {"definition_review", "match_semantics"}
            else "partial"
            if {"D", "S"} & bundles or blockers
            else "bounded_sample",
            analytical="blocked" if blockers else "exploratory",
            access="additional_permission_required"
            if data_rights
            else "external_source_required"
            if external
            else "h1_local_analysis_only",
            real_database="retention_blocked" if "T" in bundles else "external_source_required",
            validation="synthetic_reference_tested"
            if metric.id in PROTOTYPES
            else "definition_reconciled",
        ),
        mvp=mvp,
    )


def build_registry(root: Path = ROOT) -> tuple[Registry, dict]:
    """Build and validate all entries from committed definitions and reviewed local evidence."""
    canon, hashes = read_catalog(root / "docs" / "business")
    catalog = {entry.id: entry for entry in canon}
    config = root / "configs" / "metrics"
    for filename in ("mvp_selection.json", "h1_evidence.json"):
        hashes[f"configs/metrics/{filename}"] = hashlib.sha256(
            (config / filename).read_bytes()
        ).hexdigest()
    evidence = json.loads((config / "h1_evidence.json").read_text(encoding="utf-8"))
    choices = json.loads((config / "mvp_selection.json").read_text(encoding="utf-8"))
    if not 10 <= len(choices) <= 15 or any(
        key not in catalog or catalog[key].priority != "P0" for key in choices
    ):
        raise ValueError("MVP selection must contain 10 to 15 existing P0 metrics.")
    contracts = {
        key: MvpContract.model_validate({"question": catalog[key].question, **choice})
        for key, choice in choices.items()
    }
    registry = Registry(
        schema_version=1,
        mapping_version=MAPPING_VERSION,
        source_hashes=hashes,
        evidence_context=evidence["context"],
        metrics=[_entry(entry, catalog, contracts.get(entry.id), evidence) for entry in canon],
    )
    if any(entry.mvp and entry.blockers for entry in registry.metrics):
        raise ValueError("An MVP metric has unresolved baseline H1 computation blockers.")
    return registry, evidence


def summarize(registry: Registry) -> dict:
    """Count readiness independently and reverse-index overlapping dependencies."""
    scopes = {"overall": registry.metrics}
    for metric in registry.metrics:
        for key in (metric.canonical.domain, metric.canonical.priority):
            scopes.setdefault(key, []).append(metric)
    summary = {}
    for key, entries in scopes.items():
        dimensions = {
            field: dict(Counter(getattr(entry.readiness, field) for entry in entries))
            for field in Readiness.model_fields
        }
        summary[key] = {"count": len(entries), **dimensions}
    reverse = {}
    for metric in registry.metrics:
        for req in metric.requirements:
            item = reverse.setdefault(
                req.id,
                {"action": req.action, "required_by": [], "blocks_h1": [], "sole_h1_blocker": []},
            )
            item["required_by"].append(metric.canonical.id)
            if req.id in metric.blockers:
                item["blocks_h1"].append(metric.canonical.id)
                if len(metric.blockers) == 1:
                    item["sole_h1_blocker"].append(metric.canonical.id)
    return {
        "readiness": summary,
        "dependencies": reverse,
        "h1_blocker_counts": dict(
            Counter(
                "none"
                if not metric.blockers
                else "single"
                if len(metric.blockers) == 1
                else "multiple"
                for metric in registry.metrics
            )
        ),
        "mapping": {
            "field_links": sum(len(metric.fields) for metric in registry.metrics),
            "unique_paths": len(
                {field.path for metric in registry.metrics for field in metric.fields}
            ),
            "metrics_with_mapped_fields": sum(bool(metric.fields) for metric in registry.metrics),
            "state_links": dict(
                Counter(field.h1_state for metric in registry.metrics for field in metric.fields)
            ),
        },
    }


def _csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_reports(registry: Registry, evidence: dict, output: Path = OUTPUT) -> None:
    """Publish portable registry, local evidence reports and a content-addressed manifest."""
    report = summarize(registry)
    write_json(output / "registry.json", registry.model_dump(mode="json"))
    write_json(output / "gap_summary.json", {"evidence": evidence, **report})
    write_json(
        output / "mvp.json",
        [metric.model_dump(mode="json") for metric in registry.metrics if metric.mvp],
    )
    _csv(
        output / "per_kpi_readiness.csv",
        [
            {
                "id": metric.canonical.id,
                "domain": metric.canonical.domain,
                "priority": metric.canonical.priority,
                **metric.readiness.model_dump(),
                "implementation": metric.canonical.implementation,
                "blockers": " | ".join(metric.blockers),
            }
            for metric in registry.metrics
        ],
    )
    _csv(
        output / "field_mapping.csv",
        [
            {
                "id": metric.canonical.id,
                **field.model_dump(exclude={"bson_types"}),
                "bson_types": " | ".join(field.bson_types),
            }
            for metric in registry.metrics
            for field in metric.fields
        ],
    )
    _csv(
        output / "dependency_matrix.csv",
        [
            {
                "id": metric.canonical.id,
                "requirement": req.id,
                "kind": req.kind,
                "blocks_h1": req.id in metric.blockers,
                "blocks_real_db": req.id == "real_db_retention",
                "next_action": req.action,
            }
            for metric in registry.metrics
            for req in metric.requirements
        ],
    )
    files = (
        "registry.json",
        "gap_summary.json",
        "mvp.json",
        "per_kpi_readiness.csv",
        "field_mapping.csv",
        "dependency_matrix.csv",
    )
    write_json(
        output / "manifest.json",
        {
            "schema_version": registry.schema_version,
            "mapping_version": registry.mapping_version,
            "source_hashes": registry.source_hashes,
            "evidence_references": evidence["references"],
            "evidence_acquisition": evidence["acquisition_run"],
            "normalization_version": evidence["normalization_version"],
            "artifact_sha256": {
                file: hashlib.sha256((output / file).read_bytes()).hexdigest() for file in files
            },
        },
    )
