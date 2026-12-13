"""Deterministic pilot planning and in-memory minimization for Limitless."""

import hashlib
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from itertools import pairwise

from tcg_intelligence.models.common import identity
from tcg_intelligence.validation.pokemon import CATEGORIES, check_deck, valid_quantity
from tcg_intelligence.validation.portfolio import (
    EVENT_LIMIT,
    SEED,
    WEEKLY_LIMIT,
    WEEKS,
    select_top64,
)

from .card_clients import LimitlessPlay, SourceReadError
from .limitless import Record

H2_MINI_SEED = 2026


@dataclass(frozen=True, slots=True)
class Pilot:
    start: date
    end: date
    weekly: int = 10
    maximum: int = 300
    seed: int = 2026

    def __post_init__(self) -> None:
        if (
            not 0 < (self.end - self.start).days <= 184
            or not 1 <= self.weekly <= 10
            or not 1 <= self.maximum <= 300
        ):
            raise ValueError(
                "Use a positive date window up to 184 days and valid weekly and total caps."
            )

    @classmethod
    def mini(cls, end: date) -> "Pilot":
        """Plan four complete UTC ISO weeks ending on the supplied Monday."""
        if end.weekday() != 0:
            raise ValueError("The H2-mini end date must be a Monday.")
        return cls(end - timedelta(weeks=4), end, weekly=10, maximum=40, seed=H2_MINI_SEED)

    @classmethod
    def portfolio(cls, end: date) -> "Pilot":
        """Plan the approved thirteen complete UTC weeks ending on a Monday."""
        if end.weekday() != 0:
            raise ValueError("The Portfolio Dataset v1 end date must be a Monday.")
        return cls(end - timedelta(weeks=WEEKS), end, WEEKLY_LIMIT, EVENT_LIMIT, SEED)


@dataclass(frozen=True, slots=True)
class Event:
    source_id: str
    scheduled: datetime

    @property
    def week(self) -> date:
        """Return the UTC ISO-week start."""
        day = self.scheduled.date()
        return day - timedelta(days=day.weekday())


@dataclass(slots=True)
class ListingPlan:
    """A minimized page checkpoint reusable after a budget or transport stop."""

    pilot: Pilot
    next_page: int = 1
    complete: bool = False
    duplicate_count: int = 0
    events: dict[str, Event] = field(default_factory=dict)
    seen: dict[str, datetime] = field(default_factory=dict)
    last_date: datetime | None = None
    event_pages: dict[str, int] = field(default_factory=dict)

    def advance(self, api: LimitlessPlay, *, pages: int) -> None:
        """Read bounded consecutive pages and commit only validated page state."""
        if pages < 1:
            raise ValueError("A positive page allowance is required.")
        for _ in range(pages):
            if self.complete:
                return
            rows = api.listings(self.next_page)
            page = [_listing(row) for row in rows]
            dates = [event.scheduled for event in page]
            ordered = ([self.last_date] if self.last_date is not None else []) + dates
            if any(a < b for a, b in pairwise(ordered)):
                raise SourceReadError("Listing order changed. Restart discovery before sampling.")
            next_seen = {}
            duplicates = 0
            for event in page:
                previous = next_seen.get(event.source_id, self.seen.get(event.source_id))
                if previous is not None:
                    if previous != event.scheduled:
                        raise SourceReadError("A duplicate event changed date. Restart discovery.")
                    duplicates += 1
                next_seen[event.source_id] = event.scheduled
            self.seen.update(next_seen)
            self.duplicate_count += duplicates
            self.events.update(
                {
                    event.source_id: event
                    for event in page
                    if self.pilot.start <= event.scheduled.date() < self.pilot.end
                }
            )
            for event in page:
                if event.source_id in self.events:
                    self.event_pages.setdefault(event.source_id, self.next_page)
            self.next_page += 1
            if dates:
                self.last_date = dates[-1]
            self.complete = not page or dates[-1].date() < self.pilot.start

    def select(self) -> list[Event]:
        """Select stable ranked candidates round-robin across UTC weeks."""
        buckets = defaultdict(list)
        for event in self.events.values():
            buckets[event.week].append(event)
        weeks = sorted(buckets)
        for week in weeks:
            buckets[week].sort(
                key=lambda event: (
                    hashlib.sha256(f"{self.pilot.seed}:{event.source_id}".encode()).digest(),
                    event.source_id,
                )
            )
        sampled = [
            buckets[week][rank]
            for rank in range(self.pilot.weekly)
            for week in weeks
            if rank < len(buckets[week])
        ]
        return sampled[: self.pilot.maximum]

    def weekly_summary(self) -> dict[str, dict[str, int | str]]:
        """Report all requested weekly slices and their discovery coverage."""
        candidates = Counter(event.week for event in self.events.values())
        selected = Counter(event.week for event in self.select())
        week = self.pilot.start - timedelta(days=self.pilot.start.weekday())
        result = {}
        while week < self.pilot.end:
            boundary = max(week, self.pilot.start)
            if self.complete or self.last_date is not None and boundary > self.last_date.date():
                coverage = "scanned"
            elif candidates[week]:
                coverage = "partial"
            else:
                coverage = "unscanned"
            result[week.isoformat()] = {
                "listing_coverage": coverage,
                "listing_candidates": candidates[week],
                "selected": selected[week],
            }
            week += timedelta(days=7)
        return result


def _listing(row: Record) -> Event:
    key = row.get("id")
    if (
        row.get("game") != "PTCG"
        or row.get("format") != "STANDARD"
        or not isinstance(key, str)
        or not key
    ):
        raise SourceReadError("Listing game, format or identifier did not match the query.")
    try:
        instant = datetime.fromisoformat(row["date"])
        if instant.utcoffset() is None:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise SourceReadError("Listing date was not an offset-aware timestamp.") from None
    return Event(key, instant.astimezone(UTC))


def _cards(node: object, *, require_identity: bool = True) -> list[Record] | None:
    check = check_deck("PTCG", "STANDARD", node)
    if not isinstance(node, dict) or check.structure != "valid" or check.unknown_categories:
        return None
    cards = []
    for category in sorted(CATEGORIES):
        for row in node[category]:
            if not valid_quantity(row.get("count")):
                return None
            identifiers = {
                field: row[key] if isinstance(row.get(key), str) and row[key].strip() else None
                for field, key in (("set_code", "set"), ("collector_number", "number"))
            }
            if require_identity and None in identifiers.values():
                return None
            cards.append(
                {
                    "category": category,
                    **identifiers,
                    "quantity": row["count"],
                }
            )
    if sum(card["quantity"] for card in cards) != check.expected_size:
        return None
    return cards


def observe_event(
    api: LimitlessPlay, event: Event, execution_id: str, *, top64: bool = False
) -> Record:
    """Create one minimal online composition observation without player attributes."""
    detail = api.details(event.source_id)
    if _listing(detail) != event:
        return {"outcome": "detail_changed"}
    if detail.get("isOnline") is not True:
        return {"outcome": "in_person" if detail.get("isOnline") is False else "unknown_mode"}
    decks, missing, invalid = [], 0, 0
    coverage: Record = {}
    if top64:
        standings, digest = api.standings_with_digest(event.source_id)
        selection = select_top64(standings)
        positions = selection.positions
        reported = detail.get("players")
        coverage.update(
            selection.counts(),
            reported_participants=reported if type(reported) is int and reported >= 0 else None,
            standings_sha256=digest,
            placement_collisions=selection.collisions,
        )
    else:
        standings = api.standings(event.source_id)
        positions = tuple(range(len(standings)))
    structural = 0
    for position in positions:
        row = standings[position]
        node = row.get("decklist")
        if node is None:
            missing += 1
            continue
        check = check_deck("PTCG", "STANDARD", node)
        structural += check.structure == "valid" and not check.unknown_categories
        cards = _cards(node, require_identity=not top64)
        if cards is None:
            invalid += 1
        else:
            decks.append({"standing_position": position, "cards": cards})
    group = identity("pilot-observation", execution_id, "limitless_play", "PTCG", event.source_id)
    if top64:
        coverage.update(
            available_top64_decklists=len(positions) - missing,
            structurally_valid_top64_decklists=structural,
        )
    return {
        "outcome": "observed",
        "observation_group_id": group,
        "source_event_id": event.source_id,
        "scheduled_start": event.scheduled.isoformat(),
        "completion_status": "unknown",
        "standings": len(standings),
        "missing_decklists": missing,
        "ineligible_decklists": invalid,
        "eligible_decks": len(decks),
        "decks": decks,
        **coverage,
    }


@dataclass(slots=True)
class PilotCheckpoint:
    """Keep selected event references and terminal summaries in memory."""

    events: tuple[Event, ...]
    outcomes: dict[str, Record] = field(default_factory=dict)
    top64: bool = False

    @classmethod
    def from_plan(cls, plan: ListingPlan, *, top64: bool = False) -> "PilotCheckpoint":
        """Freeze selection only once the listing scan has completed."""
        if not plan.complete:
            raise ValueError("Complete listing discovery before freezing a sample.")
        if top64 and plan.pilot != Pilot.portfolio(plan.pilot.end):
            raise ValueError("Top-64 acquisition requires the fixed Portfolio Dataset v1 plan.")
        return cls(tuple(plan.select()), top64=top64)

    def observe(self, api: LimitlessPlay, execution_id: str) -> None:
        """Continue pending events and preserve completed outcomes without replacement."""
        for event in self.events:
            if event.source_id not in self.outcomes:
                result = (
                    observe_event(api, event, execution_id, top64=True)
                    if self.top64
                    else observe_event(api, event, execution_id)
                )
                self.outcomes[event.source_id] = {
                    key: value
                    for key, value in result.items()
                    if key
                    in {
                        "outcome",
                        "standings",
                        "missing_decklists",
                        "ineligible_decklists",
                        "eligible_decks",
                        "reported_participants",
                        "observed_standings",
                        "qualifying_top64",
                        "excluded_standings",
                        "missing_placements",
                        "invalid_placements",
                        "out_of_range_placements",
                        "duplicate_placement_groups",
                        "conflicting_placement_rows",
                        "available_top64_decklists",
                        "structurally_valid_top64_decklists",
                        "standings_sha256",
                        "placement_collisions",
                    }
                }

    def weekly_summary(self) -> dict[str, Counter[str]]:
        """Aggregate terminal outcomes without exposing selected identifiers."""
        weeks: dict[str, Counter[str]] = defaultdict(Counter)
        for event in self.events:
            record = self.outcomes.get(event.source_id)
            week = weeks[event.week.isoformat()]
            if record is None:
                week["uninspected"] += 1
            else:
                week[record["outcome"]] += 1
                for key in (
                    "standings",
                    "missing_decklists",
                    "ineligible_decklists",
                    "eligible_decks",
                ):
                    week[key] += record.get(key, 0)
                if self.top64 and record["outcome"] == "observed":
                    for key, value in record.items():
                        if type(value) is int and key not in {
                            "standings",
                            "missing_decklists",
                            "ineligible_decklists",
                            "eligible_decks",
                        }:
                            week[key] += value
                    week["events_with_reported_participants"] += (
                        record.get("reported_participants") is not None
                    )
        return weeks
