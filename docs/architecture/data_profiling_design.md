# Offline data profiling

Profile authorized snapshots before normalization. The [output contracts](profiling_output_contracts.md) define denominators and missingness. Use [quality guardrails](../business/data_quality_guardrails.md) to interpret coverage.

## Three layers

| Layer | Owns | Boundary |
| --- | --- | --- |
| Generic engine | Typed path traversal, schema shape/counts, missingness, collection sizes, bounded value distributions, candidate key/relationship discovery, exact join diagnostics and structured reports. Stable fingerprints and versioned counts enable future drift detection. | Accepts iterable JSON records and opaque provenance. Source and game names, identities and business eligibility have no role in generic inference. |
| Limitless adapter | Load eligible local manifest entries, verify hashes and declared response type, identify entity boundaries, preserve source run and record pointers, and produce explicitly mapped source and normalized views. | Use only the observed game catalog, tournament list, details and standings routes. Preserve raw value/type, distinguish observed, derived and unavailable mappings, and retain errors as issues. No fallback to a network request. |
| Domain validation | Check event/standing counts and consistency, placement ranges and ties, deck shape and quantity completeness, source printing key coverage and candidate identity resolution, eligibility and KPI quality. | Pokémon card categories and format quantity rules live here. Treat 60 valid Standard card quantities as quantity completeness. Legality, completion, commercial readiness and identity verification each need separate evidence. |

The initial adapter emits catalogs, list items, detail objects, standing rows and optional deck/card children. Keep lists and details separate source entities and profile joins before proposing canonical views. Identify standings using the parent tournament from manifest request context and a source row pointer. Rank is an attribute. Decks use the standing snapshot and deck slot. Card entries use group and array index, preserving collector number text and original source-set codes. Keep opaque provider, game and entity namespaces for identifiers. Preserve snapshots from multiple runs and require an explicit as-of policy when selecting a logical event view.

### Module responsibilities

The generic layer currently consists of `paths.py`, `parsing.py`, `schema.py`, `reports.py`, `equality.py`, `statistics.py`, `keys.py`, and `relationships.py`. The paths below show the broader design, including future modules.

```text
src/tcg_intelligence/profiling/
    schema.py          typed paths, traversal, schema accumulator
    statistics.py      missingness, cardinality and bounded distributions
    relationships.py   candidate enumeration, key and join diagnostics
    reports.py         versioned output models and serialization
    requirements.py    registry validation and gap evaluation
    cli.py             offline orchestration
    adapters/
        limitless.py   local manifest loader, boundaries and mappings
    domain/
        tournament.py  standing and event checks
        pokemon.py     deck structure, quantity and printing evidence
tests/
    test_profiling_schema.py
    test_profiling_statistics.py
    test_profiling_relationships.py
    test_profiling_limitless.py
    test_profiling_requirements.py
    test_profiling_cli.py
```

Prefer Python standard library collections, JSON, pathlib and hashing, pytest for tests, and existing Pydantic only where useful for boundary validation. JSON supports the registry without a YAML parser. Start with pure functions and small accumulators. Add abstractions or an alternate compute backend after evidence of a second adapter or a scale bottleneck.

### Discovery and comparison

Pass explicit entity pairs when known. For unconstrained discovery, cap paths, composite width, tested pairs and sample size, and surface caps in the run manifest. Compare exact typed values within an explicitly selected cohort. A plausible unique key requires usable coverage, nontrivial support and within-scope uniqueness. Uniqueness in a recent sample remains a candidate. Cross-run replays and unchanged snapshots can inflate counts, and source IDs may collide across namespaces. Relationship candidates use type compatibility, overlap and empirical multiplicity, with false matches likely for low-cardinality labels and shared numeric codes. No inferred candidate becomes a production constraint automatically.

Use comparable source/entity/path/grain/cohort and contract versions for future drift comparison. Track type histogram changes, field additions/removals and completeness shifts separate from changes in extraction, mapping, sampling and observed population.

## KPI requirements registry

The existing 148 canonical IDs and business definitions remain authoritative. Reserve a versioned JSON registry for executable requirements with stable field-bundle expansion, explicit entity and field references, and a definition link. At 0.2.2b.4, migrate overlapping metadata such as ID, priority and dependency references into registry ownership in one reviewed change. Generate the corresponding Markdown inventory and field-links section from registry data, with CI detecting missing IDs, orphan references and stale generated sections. Maintain metric prose and formulas solely in the Markdown definitions. During migration, validate exact agreement with the existing catalog before changing ownership. Structural, semantic and analytical evidence are per-run assessments. Keep the existing business readiness and implementation labels distinct. [Catalog](../business/kpi_catalog.md) · [Field matrix](../business/metric_data_requirements.md)

Illustrative registry fragment for an existing metric. Profiles link their findings back to these requirements.

```json
{
  "registry_version": "1.0",
  "metrics": [{
    "id": "B1-002",
    "dataset": "B",
    "priority": "P0",
    "definition_ref": "docs/business/tournament_intelligence.md#b1-002",
    "required_entities": ["tournament"],
    "required_fields": [
      {"entity": "tournament", "field": "source_tournament_id", "types": ["string"]},
      {"entity": "tournament", "field": "reported_participant_count", "types": ["integer"]}
    ],
    "optional_dimensions": ["format", "event_mode"],
    "external_dependencies": [],
    "eligibility_dependencies": ["scoped_event_identity", "one_snapshot_per_event"],
    "quality_guardrails": ["participant_count_validity", "metadata_coverage"],
    "readiness_checks": {
      "structural": ["tournament_fields_present"],
      "semantic": ["participant_count_meaning_confirmed_for_cohort"],
      "analytical": ["eligible_sample_and_coverage_sufficient"]
    }
  }]
}
```

Structural checks assess presence, shape, types and join fields. Semantic checks require evidence about interpretation, permission, scoped stability and mapping. Analytical checks evaluate eligible cohort, coverage, sample support and comparability. Use `pass`, `fail`, `unknown`, or `not_applicable` per evaluated check, with reasons and evidence references. A structural pass cannot establish semantic or analytical readiness. Allow conditions, alternative evidence requirements and explicit unmet external dependencies without treating omissions as false passes.
