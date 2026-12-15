"""Reviewed English expansion mappings and conservative printing enrichment."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Literal

from .limitless import Record

type MatchStatus = Literal["exact", "numeric-padding", "ambiguous", "conflicting", "unmatched"]


@dataclass(frozen=True, slots=True)
class SetMapping:
    """A reviewed mapping for a single English international expansion."""

    code: str
    catalog_id: str
    name: str
    example: str

    @property
    def reference(self) -> str:
        """Return the reviewed independent printing reference."""
        return f"https://limitlesstcg.com/cards/{self.code}/{self.example}"


MAPPINGS = {
    item.code: item
    for item in (
        SetMapping("TWM", "sv06", "Twilight Masquerade", "14"),
        SetMapping("SCR", "sv07", "Stellar Crown", "12"),
        SetMapping("SSP", "sv08", "Surging Sparks", "18"),
        SetMapping("JTG", "sv09", "Journey Together", "21"),
        SetMapping("DRI", "sv10", "Destined Rivals", "10"),
    )
}


@dataclass(frozen=True, slots=True)
class Printing:
    """A source printing and its observed display labels."""

    number: str
    names: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Enrichment:
    """An enrichment decision retaining both identifier namespaces."""

    source_set_code: str
    catalog_set_id: str
    set_name: str
    release_date: date | None
    inventory_count: int
    original_number: str
    status: MatchStatus
    catalog_number: str | None
    catalog_card_id: str | None
    card_name: str | None
    catalog_reference: str
    mapping_reference: str
    edition: str = "en-international"
    count_meaning: str = "Number of card entries returned by the English set endpoint"


def _padding_key(value: str) -> str | None:
    if not re.fullmatch(r"[0-9]+", value):
        return None
    return value.lstrip("0") or "0"


def match_printings(
    source: list[Printing],
    mapping: SetMapping,
    catalog: Record,
    *,
    reviewed_inventory: bool = False,
) -> list[Enrichment]:
    """Match exact strings, then apply only reviewed unpadded-to-three-digit rules."""
    if (catalog.get("id"), catalog.get("name")) != (mapping.catalog_id, mapping.name):
        raise ValueError("Catalog expansion disagrees with the reviewed mapping.")
    cards = catalog.get("cards")
    if not isinstance(cards, list) or any(
        not isinstance(row, dict)
        or any(
            not isinstance(row.get(field), str) or not row[field]
            for field in ("id", "localId", "name")
        )
        or not row["id"].startswith(mapping.catalog_id + "-")
        for row in cards
    ):
        raise ValueError("The English catalog inventory is incomplete or invalid.")
    release = catalog.get("releaseDate")
    release_date = date.fromisoformat(release) if isinstance(release, str) else None
    exact = defaultdict(list)
    numeric = defaultdict(list)
    card_ids = Counter(row["id"] for row in cards)
    raw_counts = Counter(row.number for row in source)
    source_numeric = Counter(key for row in source if (key := _padding_key(row.number)) is not None)
    for row in cards:
        exact[row["localId"]].append(row)
        if (key := _padding_key(row["localId"])) is not None:
            numeric[key].append(row)

    result = []
    for printing in source:
        number = printing.number
        key = _padding_key(number)
        candidates = exact[number]
        status: MatchStatus = "exact" if candidates else "unmatched"
        if not candidates and (
            (MAPPINGS.get(mapping.code) == mapping or reviewed_inventory)
            and key is not None
            and key == number
            and len(number) < 3
            and numeric[key]
        ):
            candidates = [
                candidate for candidate in numeric[key] if candidate["localId"] == number.zfill(3)
            ]
            if candidates:
                if len(numeric[key]) != 1 or source_numeric[key] != 1:
                    status = "ambiguous"
                else:
                    status = "numeric-padding"
        if (
            raw_counts[number] > 1
            or len(candidates) > 1
            or (len(candidates) == 1 and card_ids[candidates[0]["id"]] > 1)
        ):
            status = "ambiguous"
        chosen = candidates[0] if candidates and status in {"exact", "numeric-padding"} else None
        if chosen is not None:
            labels = set(printing.names)
            if (labels and labels != {chosen["name"]}) or (
                status == "numeric-padding" and not labels and not reviewed_inventory
            ):
                status = "conflicting" if labels else "unmatched"
                chosen = None
        result.append(
            Enrichment(
                mapping.code,
                mapping.catalog_id,
                mapping.name,
                release_date,
                len(cards),
                number,
                status,
                chosen["localId"] if chosen else None,
                chosen["id"] if chosen else None,
                chosen["name"] if chosen else None,
                f"https://api.tcgdex.net/v2/en/sets/{mapping.catalog_id}",
                mapping.reference,
            )
        )
    return result
