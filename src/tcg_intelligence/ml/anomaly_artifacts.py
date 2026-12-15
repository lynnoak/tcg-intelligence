"""Read-only JSON contract for the synthetic monitoring build."""

from pathlib import Path

from tcg_intelligence.pipeline.dashboard_demo import RUN2, directory

from .artifacts import digest, read, verify

VERSION = "adoption-monitor-1"
FILES = ("anomaly_features.json", "anomaly_results.json", "anomaly_evaluation.json")
SOURCES = (
    "weekly.json",
    "events.json",
    "model_manifest.json",
    "evidence/manifest.json",
    "evidence/observations.json",
)


def location(source: Path) -> Path:
    return source.parent / "fiction-2-anomalies"


def load_monitor(source: Path) -> tuple:
    base = location(source)
    model = verify(source)
    manifest = read(base / "anomaly_manifest.json")
    if (
        manifest["version"] != VERSION
        or manifest["acquisition"] != RUN2
        or manifest["batch_id"] != model["batch_id"]
        or any(digest(source / name) != manifest["sources"][name] for name in SOURCES)
        or any(digest(base / name) != manifest["hashes"][name] for name in FILES)
    ):
        raise ValueError("Anomaly artifacts failed provenance checks.")
    return manifest, read(base / FILES[1]), read(base / FILES[2])


def detect_set_anomalies(
    *,
    acquisition_id: str = RUN2,
    set_code: str | None = None,
    week: str | None = None,
    method: str | None = None,
    status: str | None = None,
    source: Path | None = None,
) -> list[dict]:
    """Return one JSON record per matching set, Monday and method."""
    manifest, rows, _ = load_monitor(source or directory(v2=True))
    if (
        acquisition_id != manifest["acquisition"]
        or method is not None
        and method not in manifest["methods"]
    ):
        raise ValueError("Unsupported monitoring cohort or method.")
    output = []
    for row in rows:
        if (
            set_code is not None
            and row["set_code"] != set_code
            or week is not None
            and row["week"] != week
        ):
            continue
        for name, result in row["methods"].items():
            if (
                method is not None
                and name != method
                or status is not None
                and result["status"] != status
            ):
                continue
            output.append(
                {
                    **{k: manifest[k] for k in ("version", "acquisition", "batch_id", "dataset")},
                    "evaluation_sha256": manifest["hashes"][FILES[2]],
                    "method": name,
                    **{k: v for k, v in row.items() if k not in ("methods", "growth")},
                    **result,
                    "growth": row.get("growth") if result["status"] == "adoption anomaly" else None,
                }
            )
    return output
