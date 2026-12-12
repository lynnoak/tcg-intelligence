"""Read the canonical Markdown catalog without interpreting formula prose."""

import hashlib
import re
from pathlib import Path

from .models import Canonical

ID = r"[BC]\d-\d{3}"
FILES = (
    "kpi_catalog.md",
    "tournament_intelligence.md",
    "card_market_intelligence.md",
    "metric_data_requirements.md",
    "business_use_cases.md",
    "data_quality_guardrails.md",
)
ROW = re.compile(
    rf"\| \[({ID})\]\(([\w.]+)#([\w-]+)\) \| ([^|]+?) \| (P[0-3]) \| "
    r"([A-Z_]+) \| ([A-Z_]+) \|"
)
BUNDLE = re.compile(r"\[([A-Z])\]\((?:metric_data_requirements\.md)?#([a-z])\)")


def _bundles(value: str) -> list[str]:
    parts = value.rstrip(".").split(", ")
    matches = [BUNDLE.fullmatch(part) for part in parts]
    if any(match is None or match[1].lower() != match[2] for match in matches):
        raise ValueError("Invalid metric requirement bundle reference.")
    return [match[1] for match in matches if match is not None]


def _definitions(body: str, file: str) -> dict[str, dict]:
    families = re.split(r"^## ([BC]\d .+)\n", body, flags=re.MULTILINE)
    shared = families[0].split("\n", 1)[1].strip()
    definitions = {}
    for family, section in zip(families[1::2], families[2::2], strict=True):
        parts = re.split(r"^### ([^\n]+)\n", section, flags=re.MULTILINE)
        rules = parts[0].strip()
        for metric_id, block in zip(parts[1::2], parts[2::2], strict=True):
            match = re.fullmatch(r"\*\*(.+?)\*\* — (.+?\?) (.+)\n\nInputs (.+)\.", block.strip())
            if (
                not re.fullmatch(ID, metric_id)
                or not metric_id.startswith(family[:2] + "-")
                or not match
                or metric_id in definitions
            ):
                raise ValueError(
                    f"Unrecognized or duplicate canonical definition in {file}: {metric_id}"
                )
            definitions[metric_id] = {
                "name": match[1],
                "domain": "Tournament Intelligence"
                if metric_id.startswith("B")
                else "Card & Market Intelligence",
                "family": family,
                "reference": f"docs/business/{file}#{metric_id.lower()}",
                "definition": block.strip(),
                "question": match[2],
                "calculation_text": match[3],
                "shared_rules": shared,
                "family_rules": rules,
                "use_cases": sorted(set(re.findall(r"UC-\d{2}", rules))),
                "bundles": _bundles(match[4]),
                "formula_dependencies": sorted(set(re.findall(ID, match[3])) - {metric_id}),
            }
    return definitions


def read_catalog(directory: Path) -> tuple[list[Canonical], dict[str, str]]:
    """Reconcile the index, definitions and per-KPI requirement matrix."""
    hashes = {}
    docs = {}
    for file in FILES:
        content = (directory / file).read_bytes()
        hashes[f"docs/business/{file}"] = hashlib.sha256(content).hexdigest()
        docs[file] = content.decode("utf-8").replace("\r\n", "\n")
    definitions = {}
    for file in FILES[1:3]:
        current = _definitions(docs[file], file)
        if definitions.keys() & current.keys():
            raise ValueError("Duplicate definitions across canonical documents.")
        definitions.update(current)
    matrix = {}
    for line in docs[FILES[3]].split("\n## T\n")[0].splitlines():
        if line.startswith(("| B", "| C")):
            match = re.fullmatch(rf"\| ({ID}) \| (.+) \|", line)
            if not match or match[1] in matrix:
                raise ValueError("Invalid or duplicate requirement matrix row.")
            matrix[match[1]] = _bundles(match[2])
    entries = []
    seen = set()
    for line in docs[FILES[0]].split("\n## Shared definitions and outputs")[0].splitlines():
        if not line.startswith("| ["):
            continue
        row = ROW.fullmatch(line)
        if row is None:
            raise ValueError("Invalid canonical index row.")
        metric_id, file, anchor, name, priority, readiness, implementation = row.groups()
        data = definitions.get(metric_id)
        if (
            metric_id in seen
            or data is None
            or data["name"] != name
            or data["reference"] != f"docs/business/{file}#{anchor}"
            or matrix.get(metric_id) != data["bundles"]
        ):
            raise ValueError(
                f"Canonical index, definition and requirements disagree for {metric_id}."
            )
        seen.add(metric_id)
        explicit_use_cases = {
            f"UC-0{index}"
            for index, chunk in enumerate(
                re.split(r"^## UC-0[1-3] .*", docs[FILES[4]], flags=re.MULTILINE)[1:], 1
            )
            if metric_id in re.findall(ID, chunk.split("\n## Future AI Analyst contract")[0])
        }
        definition = {**data, "use_cases": sorted(set(data["use_cases"]) | explicit_use_cases)}
        entries.append(
            Canonical(
                id=metric_id,
                priority=priority,
                original_readiness=readiness,
                implementation=implementation,
                **definition,
            )
        )
    if len(seen) != 148 or seen != definitions.keys() or seen != matrix.keys():
        raise ValueError("The canonical index, definitions and matrix must share 148 IDs.")
    if any(set(entry.formula_dependencies) - seen for entry in entries):
        raise ValueError("A formula references an unknown canonical metric.")
    return entries, hashes
