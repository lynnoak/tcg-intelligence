"""Local documentation retrieval. Run from the repository root."""

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
INDEX = Path("data/processed/knowledge.npz")
# Select whole paragraphs inside approved sections. Empty prefix includes all paragraphs.
SOURCES = {
    "docs/llm/knowledge.md": ("Active V1 interpretation", {"*": ("",)}),
    "docs/business/card_adoption_scope.md": (
        "Active printing identity",
        {"Cohorts and identity": ("Within the Limitless",)},
    ),
    "docs/architecture/card_adoption_bootstrap.md": (
        "Implemented formulas and attribution",
        {
            "Cohort and formulas": ("An eligible", "| Metric", "Identity filters"),
            "Top-5 growth contributors": ("For each exact", "This arithmetic"),
        },
    ),
    "docs/architecture/anomaly_detection.md": (
        "Frozen synthetic monitoring",
        {"Frozen detection policy": ("**Median", "**Isolation")},
    ),
    "docs/architecture/forecasting.md": (
        "Frozen synthetic selection",
        {
            "Walk-forward protocol and selection": ("Development target",),
            "Results": ("All three methods",),
        },
    ),
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def manifest(limit: int) -> dict:
    return {
        "version": 1,
        "model": MODEL,
        "revision": REV,
        "dimensions": 384,
        "normalized": True,
        "limit": limit,
        "sources": [
            {
                "path": p,
                "status_reason": s,
                "sha256": digest(Path(p).read_bytes()),
                "selection": {k: list(v) for k, v in rules.items()},
            }
            for p, (s, rules) in SOURCES.items()
        ],
    }


def chunks(path: str, content: str, rules: dict) -> list:
    lines = content.splitlines()
    stack = []
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        match = re.match(r"^(#+) (.+)", line)
        if match:
            depth = len(match[1])
            stack = [h for h in stack if h[0] < depth] + [(depth, match[2])]
            i += 1
            continue
        if not line.strip():
            i += 1
            continue
        start = i
        if line.startswith(("```", "~~~")):
            i += 1
            while i < len(lines) and not lines[i].startswith(line[:3]):
                i += 1
            i += 1
        else:
            while i < len(lines) and lines[i].strip() and not re.match(r"^#+ ", lines[i]):
                i += 1
        heads = [h for _, h in stack]
        if not heads or not line.startswith(rules.get(heads[-1], rules.get("*", ()))):
            continue
        body = "\n".join(lines[start:i])
        section = " > ".join(heads)
        out.append(
            {
                "path": path,
                "title": heads[0],
                "section": section,
                "start": start + 1,
                "end": i,
                "text": body,
                "id": digest(f"{path}:{section}:{start}:{body}".encode())[:16],
            }
        )
    return out


def corpus() -> list:
    return [
        c
        for path, (_, rules) in SOURCES.items()
        for c in chunks(path, Path(path).read_text(encoding="utf-8-sig"), rules)
    ]


def encoder() -> Any:
    from .llm.ollama_client import ram

    if ram() < 2048:
        raise MemoryError("Need 2048 MiB free RAM")
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL, revision=REV, device="cpu", local_files_only=True)
    return model


def encode(model: Any, texts: list[str], limit: int) -> np.ndarray:
    for t in texts:
        size = len(model.tokenizer.encode(t, truncation=False))
        if size > min(limit, model.max_seq_length):
            raise ValueError(
                f"{size} tokens exceeds limit. Split section or shorten question: {t[:80]}"
            )
    return model.encode(texts, normalize_embeddings=True, show_progress_bar=False)


def build(model: Any, limit: int = 256, path: Path = INDEX) -> None:
    meta = manifest(limit)
    rows = corpus()
    vectors = encode(model, [r["section"] + "\n" + r["text"] for r in rows], limit)
    meta.update(rows=rows, built=datetime.now(UTC).isoformat(), checksum=digest(vectors.tobytes()))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".tmp").open("wb") as f:
        np.savez(f, meta=json.dumps(meta), vectors=vectors)
    path.with_suffix(".tmp").replace(path)


def inspect(path: Path = INDEX) -> tuple:
    with np.load(path, allow_pickle=False) as data:
        m = json.loads(str(data["meta"]))
        v = data["vectors"]
    if (
        any(m.get(k) != x for k, x in manifest(m["limit"]).items())
        or m["rows"] != corpus()
        or v.shape != (len(m["rows"]), 384)
        or digest(v.tobytes()) != m["checksum"]
        or not np.allclose(np.linalg.norm(v, axis=1), 1)
    ):
        raise ValueError("Stale or incompatible index")
    return m, v


def retrieve(index: tuple, model: Any, question: str, k: int = 4, budget: int = 2600) -> list:
    m, v = index
    scores = v @ encode(model, [question], 256)[0]
    hits = []
    seen = set()
    for i in np.argsort(-scores, kind="stable"):
        r = m["rows"][i]
        cost = len(reference(r).encode())
        if len(hits) >= k:
            break
        if scores[i] <= 0 or cost > budget or r["text"] in seen:
            continue
        hits.append(dict(r, score=float(scores[i]), rank=len(hits) + 1))
        seen.add(r["text"])
        budget -= cost
    return hits


def reference(row: dict) -> str:
    return f"{row['id']} {row['section']}\n{row['text']}\n"
