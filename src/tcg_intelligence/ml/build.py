"""Explicit offline training, evaluation and next-week output for fiction-2."""

import sys
from importlib.metadata import version
from pathlib import Path

from tcg_intelligence.pipeline.dashboard_demo import END, HASH2, RELEASES, RUN2, directory, evidence

from .artifacts import FILES, VERSION, digest, read, write
from .evaluation import evaluate
from .features import FIELDS, TARGETS, project
from .forecasting import ALPHA, fold


def build(path: Path) -> dict:
    _, batch = evidence(path, v2=True)
    rows = read(path / "weekly.json")
    if len(rows) != 13 * len(RELEASES) or any(
        r["cohort"]["batch_id"] != batch.batch_id
        or r["cohort"]["origin"] != "synthetic"
        or r["set_code"] not in RELEASES
        or r["release_date"] != str(RELEASES[r["set_code"]])
        for r in rows
    ):
        raise ValueError("Wrong weekly batch.")
    data = project(rows)
    if data[-1]["week"] != str(END):
        raise ValueError("Unexpected target week.")
    write(path / "features.json", data)
    report = evaluate(data)
    write(path / "evaluation.json", report)
    identity = {
        "version": VERSION,
        "acquisition": RUN2,
        "dataset": "fiction-2",
        "batch_id": batch.batch_id,
        "payload": HASH2,
        "evaluation_sha256": digest(path / "evaluation.json"),
    }
    forecasts = []
    for target in TARGETS:
        selected = report[target]["selected"]
        for r in fold(data, str(END), target):
            value = r["predictions"].get(selected)
            forecasts.append(
                {
                    **identity,
                    **{
                        k: r[k]
                        for k in (
                            "set_code",
                            "target",
                            "latest",
                            "coverage",
                            "train_rows",
                            "complete_universe",
                        )
                    },
                    "origin_week": r["origin"],
                    "forecast_origin": r["week"] + "T00:00:00Z",
                    "target_week": r["week"],
                    "method": selected,
                    "prediction": value,
                    "change_pp": 100 * (value - r["latest"]) if value is not None else None,
                    "status": "available" if value is not None else "insufficient evidence",
                    "reason": r["reason"]
                    or (
                        None
                        if value is not None
                        else "Insufficient training or evaluation evidence"
                    ),
                    "uncertainty": "unquantified",
                }
            )
    write(path / "forecasts.json", forecasts)
    manifest = {
        **identity,
        "fields": FIELDS,
        "targets": TARGETS,
        "horizon_weeks": 1,
        "selection": {target: report[target]["selected"] for target in TARGETS},
        "training_policy": {
            "min_rows": 30,
            "min_weeks": 3,
            "development_weeks": 3,
            "holdout_weeks": 2,
        },
        "generator_seed": 2026,
        "source_manifest_sha256": digest(path / "evidence/manifest.json"),
        "cutoff_exclusive": str(END),
        "ridge": {"alpha": ALPHA, "solver": "svd", "scaler": "StandardScaler"},
        "python": sys.version.split()[0],
        "dependencies": {k: version(k) for k in ("scikit-learn", "numpy", "scipy", "pymongo")},
        "lock_sha256": digest(Path(__file__).resolve().parents[3] / "uv.lock"),
        "hashes": {name: digest(path / name) for name in FILES},
    }
    write(path / "model_manifest.json", manifest)
    return report


if __name__ == "__main__":
    for key, summary in build(directory(v2=True)).items():
        print(key, summary["selected"], summary["reason"])
        for phase in ("development", "final"):
            print(phase, summary[phase]["metrics"])
