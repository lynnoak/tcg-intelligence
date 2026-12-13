"""Dataset v1 limits and source-ranked cohort selection."""

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

WEEKS = 13
WEEKLY_LIMIT = 5
EVENT_LIMIT = WEEKS * WEEKLY_LIMIT
PLACEMENT_LIMIT = 64
DECK_LIMIT = EVENT_LIMIT * PLACEMENT_LIMIT
REQUEST_LIMIT = 200
MONGODB_BUDGET_MIB = 300
ARTIFACT_BUDGET_MIB = 1024
SEED = 2026
COHORT_POLICY = "portfolio-v1/top64"
PORTFOLIO_BATCH_PREFIX = "portfolio-ingestion:"


@dataclass(frozen=True, slots=True)
class Top64:
    """Selected source offsets and non-personal placement diagnostics."""

    positions: tuple[int, ...]
    missing: int
    invalid: int
    out_of_range: int
    collisions: dict[int, int]

    def counts(self) -> dict[str, int]:
        """Return aggregate accounting for every supplied row."""
        duplicate_rows = sum(self.collisions.values())
        excluded = self.missing + self.invalid + self.out_of_range + duplicate_rows
        return {
            "observed_standings": len(self.positions) + excluded,
            "qualifying_top64": len(self.positions),
            "excluded_standings": excluded,
            "missing_placements": self.missing,
            "invalid_placements": self.invalid,
            "out_of_range_placements": self.out_of_range,
            "duplicate_placement_groups": len(self.collisions),
            "conflicting_placement_rows": duplicate_rows,
        }


def select_top64(rows: list[dict[str, Any]]) -> Top64:
    """Select unique valid source placements, without backfilling ambiguous ranks."""
    by_rank: dict[int, list[int]] = defaultdict(list)
    missing = invalid = out_of_range = 0
    for offset, row in enumerate(rows):
        rank = row.get("placing")
        if rank is None:
            missing += 1
        elif type(rank) is not int:
            invalid += 1
        elif not 1 <= rank <= PLACEMENT_LIMIT:
            out_of_range += 1
        else:
            by_rank[rank].append(offset)
    return Top64(
        positions=tuple(by_rank[rank][0] for rank in sorted(by_rank) if len(by_rank[rank]) == 1),
        missing=missing,
        invalid=invalid,
        out_of_range=out_of_range,
        collisions={
            rank: len(offsets) for rank, offsets in sorted(by_rank.items()) if len(offsets) > 1
        },
    )
