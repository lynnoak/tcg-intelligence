# Integrated Limitless pipeline

The pipeline connects the existing Limitless archive reader, profiler, normalizer, Pokémon validation, artifact verifier, guarded MongoDB loader, published observation selector and KPI registry. It runs offline except for explicitly requested synthetic writes to the project’s local MongoDB. It supports the existing Limitless Play archive layout for Pokémon TCG.

```mermaid
flowchart LR
  A[Named or synthetic archive] --> B[Verify source evidence]
  B --> C[Profile and verify hashes]
  B --> D[Normalize and verify domain evidence]
  C --> E[Guarded schema]
  D --> E
  G[Access decision] --> E
  E --> F[Load and publish]
  F --> H[Read back and verify references]
  H --> I[Select coherent observations]
  K[Canonical Markdown] --> L[Registry and H1 gap assessment]
  L --> M[Synthetic metric checks]
  I --> M
  B --> R[Execution manifest]
  L --> R
  M --> R
```

| Mode | Inputs and operations |
| --- | --- |
| Synthetic | Generates three deterministic acquisitions. Dry-run verifies those fixtures and plans new stages. Apply requires a named project-owned synthetic database and runs the full workflow. |
| Local analysis | Requires the reviewed H1 acquisition and an explicit normalization execution. An optional named profile is verified and reused. Writes only the local pipeline report and registry artifacts. |
| Authorized ingestion | Uses the same H1 preflight and requires the dedicated project database name. The shared Limitless retention decision currently blocks all real database stages for both intents. |

Each command requires an evidence context, output root under project `data/processed`, and an explicit `--dry-run` or `--apply`. The current provider and game defaults are `limitless_play` and `PTCG`. The CLI accepts archive IDs and resolves them through project settings. Synthetic dry-run produces a local manifest, registry and generated fixture archives. It plans new profiling and normalization without creating those artifacts. A dry-run with explicit synthetic reuse verifies prior artifacts offline. Real modes reuse verified artifacts and never extend the retained source material.

## Quick Start

Complete the [MongoDB Quick Start](../dashboard.md#initialize-an-empty-demonstration-environment) for live synthetic apply. Use an unused eight-hex-digit database suffix for a fresh demo. Save the execution ID printed by the CLI so replay can name the exact prior run.

```powershell
$synthetic = @('--mode','synthetic','--evidence-context','synthetic','--output-dir','data/processed/pipeline/demo')
uv run --offline python scripts/run_pipeline.py @synthetic --dry-run
uv run --offline python scripts/run_pipeline.py @synthetic --apply --target-database tcg_intelligence_ingestion_test_01234567
uv run --offline python scripts/run_pipeline.py @synthetic --apply --target-database tcg_intelligence_ingestion_test_01234567 --reuse-from '<execution-id>'
```

For a controlled interruption use a fresh target and add `--interrupt` to the initial apply. Expect exit 1. Replay with `--reuse-from` and the interrupted execution ID, with the same output root and target. The original loader retries deterministic keys and verifies the batch before publication. A real abrupt process kill can leave a stale database lock. Follow the [ingestion recovery guide](ingestion_design.md) before clearing an independently verified stale lock. Retain all fixtures, business observations, and databases for inspection. Standalone MongoDB uses one batch publication gate and staged documents can remain physically present.

```powershell
$h1 = @('--evidence-context','h1','--output-dir','data/processed/pipeline/h1',
        '--run-id','20261210T142049Z-f8e714e7',
        '--normalization-id','20261211T141902Z-9fb76d59',
        '--profile-id','20261211T123456Z-8bbdaf00','--dry-run')
uv run --offline python scripts/run_pipeline.py --mode local-analysis @h1
uv run --offline python scripts/run_pipeline.py --mode authorized-ingestion --target-database tcg_intelligence @h1
```

## Stages and reporting

- `pending` and `running` are checkpoint states. `succeeded` means executed and verified. `reused` means a compatible named artifact was verified again.
- `skipped` identifies stages outside the execution scope or downstream of a failed or skipped prerequisite. `blocked` identifies a denied access decision or a dependency blocked by it. `failed` identifies an execution or verification failure.
- Exit codes are 0 for success in scope, 1 for execution failure, 2 for invalid input, and 3 for a blocked requested operation. A failure takes precedence over a blocker. Independent registry and gap stages can finish after a database blocker or failure. The H1 gap assessment uses reviewed aggregates in every mode. Synthetic examples carry a separate evidence context.

The private `execution_manifest.json` includes a physical execution ID, logical batch IDs, configuration digest, versions, evidence context, UTC timestamps, stage dependencies and durations, sanitized failure summaries, counts, validation results and artifact hashes. It is checkpointed after each stage. The profile verifier checks the declared input and output inventories, source and exact byte hashes and completeness. The normalization verifier independently reconstructs logical business evidence before any write. Synthetic reuse regenerates the canonical synthetic source archive, verifies its evidence and rechecks the previous profile and normalization artifacts against their recorded hashes. The output root and target must match the named prior execution and its workspace binding.

The synthetic fixture has two tournaments, three acquisitions, online and in-person modes, valid 60-card lists, null placements, duplicate entries and same-name printings. Routine synthetic apply leaves the third acquisition intentionally unpublished and verifies the two published acquisitions. The default selector returns two groups, explicit historical selection returns two older groups, and the withheld acquisition returns zero. The same seven fixed examples check semantics without introducing production KPI execution. H1 loading awaits documented retention permission. Real detailed archives, reports and outputs stay local and Git-ignored.
