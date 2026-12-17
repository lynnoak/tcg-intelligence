"""Build, inspect, search or evaluate the approved corpus."""

import argparse
import json
from pathlib import Path

from tcg_intelligence.config import Settings
from tcg_intelligence.knowledge import build, encoder, inspect, reference, retrieve


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["build", "inspect", "query", "evaluate", "live"])
    p.add_argument("question", nargs="?")
    p.add_argument("--limit", type=int, default=256)
    p.add_argument("-k", type=int, default=4)
    args = p.parse_args()
    if Settings().data_use_policy != "synthetic":
        p.error("Synthetic policy required")
    if args.action == "build":
        build(encoder(), args.limit)
    index = inspect()
    if args.action in ("inspect", "build"):
        print(json.dumps(index[0], indent=2))
        return
    model = encoder()
    if args.action == "query":
        if not args.question:
            p.error("Supply a question")
        print(json.dumps(retrieve(index, model, args.question, args.k), indent=2))
        return
    cases = json.loads(Path("configs/llm/knowledge.json").read_text(encoding="utf-8-sig"))
    if args.action == "live":
        from tcg_intelligence.knowledge_answer import respond

        with Path("data/processed/knowledge-live.jsonl").open("x", encoding="utf-8") as f:
            for q, *_ in cases[:6]:
                result = respond(q, retrieve(index, model, q, args.k))
                print(json.dumps(result), file=f, flush=True)
                print(result["status"], flush=True)
                if "MemoryError" in result["status"]:
                    break
        return
    for q, label, *_ in cases:
        hits = retrieve(index, model, q, args.k)
        keys = [f"{Path(r['path']).stem}:{r['start']}" for r in hits]
        print(
            label,
            keys.index(label) + 1 if label in keys else "-",
            sum(len(reference(r).encode()) for r in hits),
            keys,
        )


if __name__ == "__main__":
    main()
