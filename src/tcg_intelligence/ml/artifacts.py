"""Versioned JSON artifacts. Dashboard reads never fit or deserialize models."""

import json
from hashlib import sha256
from pathlib import Path

from tcg_intelligence.pipeline.dashboard_demo import END, HASH2, RUN2, directory

from .features import FIELDS, TARGETS

VERSION = "set-week-1"
FILES = ("weekly.json", "features.json", "evaluation.json", "forecasts.json")


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def write(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False), encoding="utf-8")


def read(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def verify(path: Path) -> dict:
    manifest = read(path / "model_manifest.json")
    if (
        manifest["version"] != VERSION
        or manifest["acquisition"] != RUN2
        or manifest["payload"] != HASH2
        or manifest["cutoff_exclusive"] != str(END)
        or manifest["fields"] != list(FIELDS)
        or manifest["source_manifest_sha256"] != digest(path / "evidence/manifest.json")
        or manifest["evaluation_sha256"] != manifest["hashes"]["evaluation.json"]
        or any(digest(path / name) != manifest["hashes"][name] for name in FILES)
    ):
        raise ValueError("Stale forecast artifacts. Run the offline build.")
    return manifest


def forecast_set_adoption(set_code: str, target: str, *, path: Path | None = None) -> dict:
    """Return one verified synthetic forecast from the offline build."""
    path = path or directory(v2=True)
    verify(path)
    if target not in TARGETS:
        raise ValueError("Unsupported forecast target.")
    for row in read(path / "forecasts.json"):
        if (row["set_code"], row["target"]) == (set_code, target):
            return row
    raise ValueError("Set outside the declared cohort.")
