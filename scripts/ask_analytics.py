"""Inspect one supervised question or run the frozen synthetic comparison."""

import argparse
import hashlib
import json
import os
import platform
import re
import sys
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from time import sleep
from uuid import uuid4

import httpx

from tcg_intelligence.config import Settings
from tcg_intelligence.llm.analytics import Analytics, Result, definitions, demo, schemas
from tcg_intelligence.llm.ollama_client import HOST, SETTINGS, ram, resources
from tcg_intelligence.llm.supervised import MODEL, PROMPT, Interface, Local, run
from tcg_intelligence.llm.workflow import DEFAULT, ask, assess, configure
from tcg_intelligence.storage.business_target import open_business_database

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/llm"


def score(case: dict, log: dict, expected: dict) -> dict:
    calls = log.get("requests", [])
    if not case["tool"]:
        return {"refused": not calls and log["status"] == "unsupported"}
    target = expected[case["id"].split("-")[0]]
    selected = len(calls) == 1 and calls[0].get("name") == case["tool"]

    actual = (
        Result.model_validate(log["result"]).model_dump(exclude={"execution_id"}, exclude_none=True)
        if "result" in log
        else None
    )
    return {
        "selected": selected,
        "arguments": selected and log.get("normalized") == target["filters"],
        "agreement": actual == target,
        "grounded": log["status"] == "validated" and actual == target,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--question")
    mode.add_argument("--evaluate", action="store_true")
    mode.add_argument(
        "--continue-run", help="Run only unattempted cases from an interrupted evaluation."
    )
    mode.add_argument("--schemas", action="store_true")
    parser.add_argument("--interface", choices=["native", "langchain"], default="langchain")
    parser.add_argument(
        "--interpret",
        action="store_true",
        help="Request a second, strictly validated interpretation for a single question.",
    )
    mode.add_argument("--reliability", action="store_true")
    mode.add_argument("--resume", help="Continue a frozen reliability run.")
    parser.add_argument("--model", choices=[DEFAULT, MODEL])
    parser.add_argument("--schema", choices=["V2", "V3", "V4"])
    parser.add_argument("--repair", action=argparse.BooleanOptionalAction, default=None)
    args = parser.parse_args()
    reliability = bool(args.reliability or args.resume)
    if not args.question and (
        args.model
        or args.schema
        or args.repair is not None
        or args.interpret
        or args.interface != "langchain"
    ):
        parser.error("Configuration overrides require --question")
    model = args.model or (MODEL if args.evaluate or args.continue_run else DEFAULT)
    schema = args.schema or ("V2" if args.evaluate or args.continue_run else "V3")
    repair = args.repair is not False and not (args.evaluate or args.continue_run)
    if args.continue_run:
        args.evaluate = True
    if args.schemas:
        (CONFIG / "analytics_schemas.json").write_text(
            json.dumps(schemas(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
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
        raise ValueError("This CLI only permits synthetic data")
    inputs = {
        k: (CONFIG / f"analytics_{k}.json").read_text(encoding="utf-8")
        for k in ("cases", "schemas", "expected")
    }
    if json.loads(inputs["schemas"]) != schemas():
        raise ValueError("Refresh the schema snapshot")
    expected = json.loads(inputs["expected"])
    cases = json.loads(inputs["cases"])["cases"]
    if len(cases) != 15 or len({c["id"] for c in cases}) != 15:
        raise ValueError("Invalid benchmark")
    if reliability:
        cases = []
        for key in ("ablation_cases", "reliability_cases"):
            inputs[key] = (CONFIG / f"{key}.json").read_text(encoding="utf-8")
            group = json.loads(inputs[key])["cases"]
            if len(group) != 6:
                raise ValueError("Invalid group")
            cases.extend(dict(c, provider="langchain") for c in group)
    elif not args.evaluate:
        cases = [{"question": args.question, "provider": args.interface, "id": "question"}]
    provider = None if args.evaluate else configure(model, schema, args.interface)
    prompt = provider.prompt if provider else PROMPT
    local = provider.native if provider else Local(model)
    client = local.client
    digest = next(m.digest for m in client.list().models if m.model == model)
    directory = (
        ROOT
        / "data/processed/llm"
        / (datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-analytics-") + uuid4().hex[:8])
    )
    if reliability:
        directory = directory.with_name(directory.name.replace("analytics", "reliable"))
        if args.resume:
            if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-reliable-[0-9a-f]{8}", args.resume):
                raise ValueError("Invalid run ID")
            directory = directory.parent / args.resume
    if not args.resume:
        directory.mkdir(parents=True)
    print(directory.name, flush=True)

    def save(name: str, value: dict) -> None:
        tmp = directory / f"{name}.tmp"
        tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")

        tmp.replace(directory / f"{name}.json")

    _, batch = demo.evidence(demo.directory(v2=True), v2=True)
    manifest = {
        "run": directory.name,
        "model": model,
        "interface": "per case" if args.evaluate else args.interface,
        "thinking": local.thinking,
        "internal": "V2",
        "max_repairs": int(repair),
        "tools": provider.tools if provider else schemas()["tools"],
        "digest": digest,
        "settings": SETTINGS,
        "interpretation_requested": args.evaluate or args.interpret,
        "python": platform.python_version(),
        "versions": {
            k: version(k) for k in ("ollama", "langchain-core", "langchain-ollama", "pydantic")
        },
        "server": httpx.get(HOST + "/api/version", trust_env=False, timeout=5).json()["version"],
        "prompt": prompt,
        "prompt_version": "2.0" if args.evaluate else "2.1.2",
        "dataset": "fiction-2",
        "batch": batch.batch_id,
        "hashes": {
            k: hashlib.sha256(v.encode()).hexdigest()
            for k, v in {**inputs, "prompt": prompt}.items()
        },
        "schema_version": schema[1] + ".0",
        "pending": [c["id"] for c in cases],
    }
    if reliability:
        manifest["hashes"].update(
            {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in [Path(__file__), *(ROOT / "src/tcg_intelligence/llm").glob("*.py")]
            }
        )
    if args.resume:
        previous = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        if any(previous[k] != v for k, v in manifest.items() if k != "pending"):
            raise ValueError("Frozen experiment changed")
        cases = [c for c in cases if not (directory / (c["id"] + ".json")).exists()]
        if not cases:
            raise ValueError("Already complete")
        manifest["pending"] = [c["id"] for c in cases]
        manifest["interruptions"] = previous.get("interruptions", []) + [
            {k: previous.get(k) for k in ("before", "after", "stop")}
        ]
    if args.continue_run:
        if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-analytics-[0-9a-f]{8}", args.continue_run):
            raise ValueError("Invalid run ID")
        parent = directory.parent / args.continue_run
        old = json.loads((parent / "manifest.json").read_text(encoding="utf-8"))
        if any(
            old[k] != manifest[k]
            for k in ("hashes", "model", "digest", "settings", "versions", "batch")
        ):
            raise ValueError("Evaluation inputs changed")
        cases = [
            c
            for c in cases
            if c["id"] in old["pending"] and not (parent / (c["id"] + ".json")).exists()
        ]
        if not cases:
            raise ValueError("No outstanding cases")
        manifest["continued_from"] = parent.name
        manifest["pending"] = [c["id"] for c in cases]
    for key, v in inputs.items():
        save(key, json.loads(v))
    save("manifest", manifest)
    with open_business_database(settings) as db:
        session = Analytics(db, batch)
        registry = definitions(session, include_threshold=not args.evaluate)
        providers = (
            {}
            if provider
            else {name: Interface(name, local) for name in {c["provider"] for c in cases}}
        )
        before = manifest["before"] = resources(client)
        save("manifest", manifest)
        print(before["ram_mib"], before["vram_mib"], flush=True)
        if before["loaded"] or before["ram_mib"] < 2048 or before["vram_mib"] < 5400:
            raise RuntimeError("Need idle Ollama, 2048 MiB RAM and 5400 MiB VRAM free")
        errors = 0
        try:
            for case in cases:
                if ram() < 1024:
                    raise MemoryError("Memory guard")
                record = (
                    ask(
                        case["question"],
                        provider,
                        session,
                        schema=schema,
                        repair=repair,
                        interpret=args.interpret,
                    )
                    if provider
                    else run(
                        case["question"],
                        providers[case["provider"]],
                        registry,
                        interpret=args.evaluate or args.interpret,
                    )
                )
                record.update(id=case["id"], provider=case["provider"])
                if reliability:
                    record["score"] = assess(case, record)
                if args.evaluate:
                    record["score"] = score(case, record, expected)
                    record["outcome"].update(
                        scope=record["score"].get("arguments"),
                        success=record["score"].get("grounded", record["score"].get("refused")),
                    )
                save(case["id"], record)
                record["resources"] = resources(client)
                save(case["id"], record)
                manifest["pending"].remove(case["id"])
                save("manifest", manifest)
                print(
                    case["id"],
                    record["status"],
                    round(record["seconds"], 2),
                    record.get("score"),
                    flush=True,
                )
                if not args.evaluate and not reliability:
                    print(
                        json.dumps(
                            {
                                k: v
                                for k, v in record.items()
                                if k not in ("passes", "resources", "answer", "result", "attempts")
                                and (k != "final" or "presentation" not in record)
                            },
                            ensure_ascii=False,
                            indent=2,
                        )
                    )
                errors = errors + 1 if record["status"] == "runtime_error" else 0
                if record["resources"]["ram_mib"] < 1024:
                    raise MemoryError("Memory guard")
                if errors >= 2 or "MemoryError" in record.get("error", ""):
                    raise RuntimeError("Runtime failure")
        except (RuntimeError, MemoryError) as exc:
            manifest["stop"] = str(exc)
            raise
        finally:
            if any(m.model == model for m in client.ps().models):
                client.generate(model=model, keep_alive=0)
                for _ in range(30):
                    if not client.ps().models:
                        break
                    sleep(1)
            manifest["after"] = resources(client)
            save("manifest", manifest)


if __name__ == "__main__":
    main()
