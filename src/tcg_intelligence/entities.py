"""Dataset-scoped display metadata and exact printing lookup."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path

Key = tuple[str, str, str]


def normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def fictional(code: str, number: str) -> str:
    return f"Fable {code} {int(number)}" if number.isdecimal() else ""


@dataclass(frozen=True)
class Resolution:
    reference: str
    lookup: str
    status: str
    identities: tuple[Key, ...]
    labels: tuple[str, ...]
    provenance: str
    reason: str
    basis: str = ""


@dataclass
class Catalog:
    cards: dict[Key, str]
    sets: dict[str, str]
    dates: dict[str, date]
    provenance: str

    @classmethod
    def fiction(cls, printings: set) -> "Catalog":
        from .pipeline.dashboard_demo import RELEASES

        return cls(
            {("PTCG", s, n): fictional(s, n) for s, n in printings},
            {},
            RELEASES.copy(),
            "fiction-2",
        )

    @classmethod
    def portfolio(cls, policy: str, base: Path) -> "Catalog":
        if policy != "real_local_research" or base.name != "catalog-v2":
            raise ValueError("Private research policy and verified catalog v2 required")
        from .pipeline.private_analytics import metadata

        sets, dates, cards = metadata(base)
        return cls(
            {("PTCG", s, n): v for (s, n), v in cards.items()},
            sets,
            dates,
            "private portfolio-v1 / TCGdex catalog-v2",
        )

    def label(self, code: str, number: str | None = None) -> str:
        parts = [
            code,
            number,
            self.cards.get(("PTCG", code, number)) if number else None,
            self.sets.get(code),
        ]
        return " · ".join(filter(None, parts))

    def expansion(self, name: str | None, code: str | None = None) -> str | None:
        codes = {s for _, s, _ in self.cards} | set(self.sets)
        if name is not None:
            options = [
                s
                for s, v in self.sets.items()
                if normalized(v) == normalized(name) and (code is None or s == code)
            ]
            if len(options) != 1:
                raise ValueError("Unknown, conflicting or ambiguous expansion")
            return options[0]
        if code is not None and code not in codes:
            raise ValueError("Unknown expansion code")
        return code

    def resolve(
        self,
        name: str | None = None,
        code: str | None = None,
        number: str | None = None,
        policy: str = "exact",
        expansion: str | None = None,
        game: str = "PTCG",
    ) -> Resolution:
        ref = name if name is not None else f"{game} {code} {number}"
        lookup = normalized(ref)

        def result(status: str, keys: list, reason: str = "", basis: str = "") -> Resolution:
            return Resolution(
                ref,
                lookup,
                status,
                tuple(keys),
                tuple(self.label(s, n) for _, s, n in keys),
                self.provenance,
                reason,
                basis,
            )

        if policy not in ("all", "latest", "exact", "clarify"):
            raise ValueError("Invalid printing policy")
        try:
            code = self.expansion(expansion, code)
        except ValueError as exc:
            return result("conflict" if code and expansion else "unknown", [], str(exc))
        if name is None and (not code or not number):
            return result("unknown", [], "Specify a card name or complete printing.")
        pool = [
            k
            for k, v in self.cards.items()
            if k[0] == game and (name is None or lookup and normalized(v) == lookup)
        ]
        keys = sorted(
            k for k in pool if (code is None or k[1] == code) and (number is None or k[2] == number)
        )
        if not keys:
            return result(
                "conflict" if pool and name else "unknown",
                [],
                "No observed printing matches these constraints.",
            )
        if policy == "clarify" or policy == "exact" and len(keys) > 1:
            return result("clarify", keys, "Select one observed printing or compare all.")
        if policy == "latest":
            if any(not self.dates.get(s) for _, s, _ in keys):
                return result("clarify", keys, "Missing expansion release date.")
            latest = max(self.dates[s] for _, s, _ in keys)
            winners = [k for k in keys if self.dates[k[1]] == latest]
            if len(winners) != 1:
                return result("clarify", keys, "Tied expansion release dates.")
            return result("resolved", winners, basis=f"Expansion release date proxy: {latest}")
        if len(keys) > 5:
            return result("limit", keys, "Filter to at most five printings.")
        return result("resolved", keys)


def detect(text: str, labels: set[str]) -> tuple[str | None, str]:
    """Consume one longest complete label. Require quotes for ordinary single words."""
    hits = []
    for label in sorted({normalized(v) for v in labels if v}, key=lambda v: (-len(v), v)):
        if " " not in label and not any(c.isdigit() for c in label):
            continue
        for m in re.finditer(r"(?<![\w'-])" + re.escape(label) + r"(?![\w'-])", text):
            if not any(a <= m.start() and b >= m.end() for a, b, _ in hits):
                hits.append((*m.span(), label))
    if not hits:
        return None, text
    if len(hits) != 1:
        raise ValueError("Quote one exact name.")
    a, b, label = hits[0]
    if re.match(r" (?:ex|vmax|vstar|gx|v)\b", text[b:]):
        raise ValueError("Unknown name suffix")
    return label, text[:a] + " " + text[b:]
