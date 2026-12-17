"""Run a single frozen comparison on the local Windows workstation."""

import argparse
import hashlib
import json
import platform
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from time import sleep
from uuid import uuid4

import httpx
import ollama
from pydantic import BaseModel

from tcg_intelligence.llm.benchmark_tools import SOURCE
from tcg_intelligence.llm.evaluation import PROMPT, scenario
from tcg_intelligence.llm.ollama_client import HOST, SETTINGS, Local, resources
from tcg_intelligence.llm.registry import schemas

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/llm"
TAGS = ["qwen2.5:7b", "qwen2.5:3b"]


def encode(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def digest(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


class Probe(BaseModel):
    answer: int


def smoke(local: Local) -> dict:
    result = {}
    for name, prompt, options in [
        ("basic", "Reply with OK.", {}),
        ("structured", "Return answer equal to 6.", {"format": Probe.model_json_schema()}),
    ]:
        item = result[name] = {"passes": []}
        try:
            msg = local.chat(item["passes"], [{"role": "user", "content": prompt}], **options)
            item["ok"] = (
                Probe.model_validate_json(msg["content"], strict=True).answer == 6
                if options
                else bool(msg["content"].strip())
            )
        except (
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            RuntimeError,
            MemoryError,
            OSError,
            httpx.HTTPError,
            ollama.ResponseError,
        ) as exc:
            item["error"] = str(exc)
            if isinstance(exc, MemoryError) or name == "basic":
                return result
    result["native"] = scenario(
        {
            "id": "smoke",
            "question": "Use query_set_adoption to report NOVA penetration (C2-002) for the default week.",
            "tool": "query_set_adoption",
            "args": {
                "set_code": "NOVA",
                "metric": "C2-002",
                "period": "week",
                "start": "2026-01-12",
                "end": "2026-01-19",
            },
            "facts": [50],
        },
        local.chat,
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schemas", action="store_true")
    args = parser.parse_args()
    snapshot = CONFIG / "tool_schemas.json"
    schema = encode(schemas())
    if args.schemas:
        snapshot.write_text(schema, encoding="utf-8", newline="\n")
        return
    if schema != snapshot.read_text(encoding="utf-8"):
        raise ValueError("Stale schema snapshot")
    dataset = (CONFIG / "benchmark_cases.json").read_text(encoding="utf-8")
    cases = json.loads(dataset)["cases"]
    if len(cases) != 12 or len({c["id"] for c in cases}) != 12:
        raise ValueError("Expected 12 unique cases")
    path = (
        ROOT
        / "data/processed/llm"
        / (datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex[:8])
    )
    path.mkdir(parents=True)
    print(path.name, flush=True)

    def save(name: str, value: object) -> None:
        (path / (name + ".json")).write_text(encode(value), encoding="utf-8")

    client = Local(TAGS[0]).client
    installed = {m.model: m.digest for m in client.list().models}
    manifest = {
        "run": path.name,
        "python": platform.python_version(),
        "sdk": version("ollama"),
        "ollama": httpx.get(HOST + "/api/version", trust_env=False, timeout=5).json()["version"],
        "models": {t: installed[t] for t in TAGS},
        "settings": SETTINGS,
        "prompt": PROMPT,
        "prompt_version": "1",
        "prompt_hash": digest(PROMPT),
        "schema_version": "1.0",
        "schema_hash": digest(schema),
        "fixture": SOURCE,
        "dataset_version": json.loads(dataset)["version"],
        "dataset_hash": digest(dataset),
        "diagnostics": [],
        "pending": {t: [c["id"] for c in cases] for t in TAGS},
        "resources": {},
    }
    save("manifest", manifest)
    save("cases", json.loads(dataset))
    save("schemas", schemas())
    for tag in TAGS:
        local = Local(tag)
        key = tag.split(":")[1]
        stats = manifest["resources"][tag] = {"before": resources(client)}
        try:
            before = stats["before"]
            if before["loaded"] or before["ram_mib"] < 2048 or before["vram_mib"] < 5400:
                raise RuntimeError(f"Insufficient idle resources: {before}")
            try:
                probes = smoke(local)
                save(key + "-smoke", probes)
                stats["warm"] = resources(client)
                if "native" not in probes or (
                    "error" in probes["structured"] and probes["native"].get("runtime_error")
                ):
                    raise RuntimeError("Smoke runtime failure")
                failures = 0
                for c in cases:
                    r = scenario(c, local.chat)
                    save(key + "-" + c["id"], r)
                    manifest["pending"][tag].remove(c["id"])
                    stats[c["id"]] = resources(client)
                    save("manifest", manifest)
                    print(key, c["id"], r["score"], r.get("error", "")[:60], flush=True)
                    failures = failures + 1 if r.get("runtime_error") else 0
                    if (
                        failures >= 2
                        or "memory" in r.get("error", "").lower()
                        or stats[c["id"]]["ram_mib"] < 1024
                    ):
                        raise RuntimeError("Repeated failure or memory pressure")
            finally:
                if any(m.model == tag for m in client.ps().models):
                    client.generate(model=tag, keep_alive=0)
                    for _ in range(30):
                        if not client.ps().models:
                            break
                        sleep(1)
                stats["after"] = resources(client)
                if stats["after"]["loaded"]:
                    raise RuntimeError("Model still resident")
        except Exception as exc:
            manifest["stop"] = str(exc)
            raise
        finally:
            save("manifest", manifest)


if __name__ == "__main__":
    main()
