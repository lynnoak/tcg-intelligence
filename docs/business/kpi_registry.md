# Machine-readable KPI registry

Phase 0.2.2b.4 produces 148 definitions from the canonical Markdown catalog. The catalog owns names, IDs, priorities, and original statuses. The linked tournament and card/market specifications own the definition prose, use cases, formulas, and family and shared eligibility rules. The registry preserves that text and its source reference. MVP contracts explicitly expose numerator, denominator and unit. Outside the MVP, these components remain in the canonical prose when they lack structured fields. Formula references are descriptive metadata.

The converter reconciles unique IDs, names, anchors and bundle lists across the catalog, definition sections and requirements matrix. It rejects missing rows, duplicate IDs and unsupported block formats. To change a KPI, edit its canonical Markdown first, align the linked requirement matrix, review the technical crosswalk and any MVP contract, then regenerate and run tests. There is one generated registry, with schema version 1 and technical crosswalk version 1. The manifest records source and report hashes. Canonical Markdown remains authoritative for business questions, formula choices and eligibility policies.

The technical crosswalk maps requirement bundles and referenced formulas to actual scalar Pydantic paths and BSON types. Fields have required or optional status, nullable and omittable flags, and an H1 evidence label. The crosswalk conservatively includes shared bundle inputs for wider definition families. The MVP contracts state the exact numerator and denominator and preserve named variants. Unknown, unmeasured, proposed, externally required and access-restricted dependencies remain visible. Review issues identify unresolved policies such as the large-event threshold, selection of a similarity method, rank ambiguity and price provider precedence.

```powershell
uv run --offline python scripts/build_kpi_registry.py
uv run --offline python scripts/analyze_kpi_gaps.py --evidence-context h1
uv run --offline python scripts/validate_metric_examples.py
uv run --offline python scripts/validate_metric_examples.py --mongodb
```

Files appear in the Git-ignored `data/processed/kpi_registry/` directory. The registry configuration references previously reviewed aggregate H1 evidence. Running the reports does not read raw or normalized H1 data. The optional MongoDB command creates a new, guarded local synthetic database on each run. Keep its exact name with the synthetic report. [Gap analysis](kpi_gap_analysis.md) · [MVP selection](mvp_metric_selection.md) · [Result contract](../architecture/metric_contracts.md)
