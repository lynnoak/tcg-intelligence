"""Frozen Phase 2.1.1 study with local-only ChatOllama and wire diagnostics."""

import argparse
import hashlib
import json
import os
import platform
from datetime import UTC, datetime
from functools import partial
from importlib.metadata import version
from pathlib import Path
from time import sleep
from uuid import uuid4

import httpx
import ollama

from tcg_intelligence.config import Settings
from tcg_intelligence.llm.ablation import (
    CONFIG,
    Candidate,
    Catalog,
    observe,
    prepare,
    read,
    score,
    smoke,
    summarize,
)
from tcg_intelligence.llm.analytics import Analytics, definitions, demo, schemas
from tcg_intelligence.llm.ollama_client import HOST, Local, ram, resources
from tcg_intelligence.llm.simplified import snapshot
from tcg_intelligence.llm.supervised import Interface, run
from tcg_intelligence.storage.business_target import open_business_database


def save(folder: Path, name: str, value: dict) -> None:
    (folder / f"{name}.json").write_text(
        json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def evaluate(
    folder: Path, manifest: dict, model: Candidate, letter: str, registry: dict, local: Local
) -> None:
    client = local.client
    stats = manifest["resources"][letter] = {"before": resources(client)}
    b = stats["before"]
    print(letter, b["ram_mib"], b["vram_mib"], flush=True)
    if b["loaded"] or b["ram_mib"] < 2048 or b["vram_mib"] < 5400:
        raise RuntimeError("Need idle Ollama, 2048 MiB RAM and 5400 MiB VRAM free")
    wire = []
    options = {
        **model.options(),
        "sync_client_kwargs": {"event_hooks": {"response": [partial(observe, model, wire)]}},
    }
    protocol = manifest["inputs"]["ablation_protocol"]
    provider = Interface("langchain", local, chain_options=options)
    probe = {"passes": [], "wire": wire, "status": "failed"}
    try:
        try:
            smoke(provider, probe)
        except (ValueError, ollama.ResponseError, httpx.HTTPError, RuntimeError) as exc:
            probe["error"] = str(exc)[:300]
            for key in manifest["states"]:
                if key.startswith(letter) and manifest["states"][key] == "pending":
                    manifest["states"][key] = "incompatible"
            return
        finally:
            save(folder, letter + "-smoke", probe)
        failures = 0
        for n, v in enumerate(("V2", "V3"), 1):
            provider.tools = manifest["inputs"]["analytics_schemas" if n == 1 else "v3_schemas"][
                "tools"
            ]
            provider.prompt = protocol["common"] + "\n" + protocol[v]
            for case in manifest["inputs"]["ablation_cases"]["cases"]:
                key = letter + str(n) + "-" + case["id"]
                if manifest["states"][key] != "pending":
                    continue
                if ram() < 1024:
                    raise MemoryError("Less than 1024 MiB RAM free")
                wire.clear()
                record = run(
                    case["question"], provider, registry, prepare=partial(prepare, v, wire=wire)
                )
                record.update(
                    wire=wire,
                    model=model.tag,
                    schema=v,
                    configuration=letter + str(n),
                    case=case["id"],
                )
                record["score"] = score(case, record)
                record["outcome"].update(
                    scope=record["score"]["semantic"], success=record["score"]["success"]
                )
                save(folder, key, record)
                manifest["states"][key] = record["score"]["classification"]
                record["resources"] = resources(client)
                save(folder, key, record)
                save(folder, "manifest", manifest)
                print(
                    key,
                    record["status"],
                    round(record["seconds"], 2),
                    record["score"]["success"],
                    flush=True,
                )
                failures = failures + 1 if record["status"] == "runtime_error" else 0
                if (
                    failures >= 2
                    or record["resources"]["ram_mib"] < 1024
                    or "MemoryError" in record.get("error", "")
                ):
                    raise RuntimeError("Repeated failure or memory pressure")
    finally:
        if any(m.digest == model.digest and m.model == model.tag for m in client.ps().models):
            client.generate(model=model.tag, keep_alive=0)
            for _ in range(30):
                if not client.ps().models:
                    break
                sleep(1)
        stats["after"] = resources(client)
        save(folder, "manifest", manifest)
        if stats["after"]["loaded"]:
            raise RuntimeError("Model still resident")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schemas", action="store_true")
    parser.add_argument("--resume")
    args = parser.parse_args()
    if args.schemas:
        save(CONFIG, "v3_schemas", snapshot())
        return
    for name in (
        "LANGSMITH_TRACING",
        "LANGCHAIN_TRACING",
        "LANGCHAIN_TRACING_V2",
        "LANGSMITH_TRACING_V2",
    ):
        os.environ[name] = "false"
    settings = Settings()
    if settings.data_use_policy != "synthetic":
        raise ValueError("Only synthetic evaluation allowed")
    inputs = {
        k: read(k)
        for k in (
            "models",
            "analytics_schemas",
            "v3_schemas",
            "ablation_protocol",
            "ablation_cases",
        )
    }
    if inputs["analytics_schemas"] != schemas() or inputs["v3_schemas"] != snapshot():
        raise ValueError("Stale schemas")
    cases = inputs["ablation_cases"]["cases"]
    if [c["id"] for c in cases] != [f"Q0{i}" for i in range(1, 7)]:
        raise ValueError("Expected Q01 through Q06")
    models = Catalog.model_validate(inputs["models"]).models
    root = CONFIG.parents[1] / "data/processed/llm"
    folder = root / (datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-study-") + uuid4().hex[:8])
    folder.mkdir(parents=True)
    print(folder.name, flush=True)
    client = Local(models[0].tag).client
    installed = {m.model: m.digest for m in client.list().models}
    if any(installed.get(m.tag) != m.digest for m in models):
        raise ValueError("Local digest mismatch")
    manifest = {
        "run": folder.name,
        "python": platform.python_version(),
        "server": httpx.get(HOST + "/api/version", trust_env=False, timeout=5).json()["version"],
        "packages": {
            k: version(k) for k in ("ollama", "langchain-core", "langchain-ollama", "pydantic")
        },
        "inputs": inputs,
        "resources": {},
        "states": {
            letter + n + "-" + c["id"]: "pending" for letter in "ABC" for n in "12" for c in cases
        },
        "hashes": {
            k: hashlib.sha256(json.dumps(val, sort_keys=True).encode()).hexdigest()
            for k, val in inputs.items()
        },
    }
    if args.resume:
        parent = root / args.resume
        if parent.resolve().parent != root.resolve() or "-study-" not in parent.name:
            raise ValueError("Invalid run")
        old = json.loads((parent / "manifest.json").read_text("utf-8"))
        if any(old[k] != manifest[k] for k in ("hashes", "packages", "server")):
            raise ValueError("Inputs changed")
        manifest["states"] = old["states"]
        manifest["continued_from"] = parent.name
        for key in manifest["states"]:
            if (parent / (key + ".json")).exists() and manifest["states"][key] == "pending":
                raise ValueError("Unresolved earlier evidence")
    save(folder, "manifest", manifest)
    try:
        _, batch = demo.evidence(demo.directory(v2=True), v2=True)
        with open_business_database(settings) as db:
            registry = definitions(Analytics(db, batch))
            for letter, model in zip("ABC", models, strict=True):
                if any(
                    k.startswith(letter) and v == "pending" for k, v in manifest["states"].items()
                ):
                    evaluate(folder, manifest, model, letter, registry, Local(model.tag))
    except (
        MemoryError,
        RuntimeError,
        ValueError,
        OSError,
        httpx.HTTPError,
        ollama.ResponseError,
    ) as exc:
        manifest["stop"] = str(exc)[:300]
        raise
    finally:
        save(folder, "manifest", manifest)
        records = []
        current = folder
        seen = set()
        while current.name not in seen and current.resolve().parent == root.resolve():
            seen.add(current.name)
            for path in current.glob("[ABC][12]-Q??.json"):
                record = json.loads(path.read_text(encoding="utf-8"))
                if "resources" in record:
                    records.append(record)
            previous = json.loads((current / "manifest.json").read_text(encoding="utf-8")).get(
                "continued_from"
            )
            if not previous:
                break
            current = root / previous
        save(folder, "summary", summarize(records))


if __name__ == "__main__":
    main()
