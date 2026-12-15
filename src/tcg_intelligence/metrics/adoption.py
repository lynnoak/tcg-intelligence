"""Calculate scoped source-printing and set adoption from published observations."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from tcg_intelligence.adapters.limitless import PROVIDER
from tcg_intelligence.storage.artifact_reader import Document
from tcg_intelligence.storage.ingestion import select_observations
from tcg_intelligence.storage.mongodb import MongoDatabase
from tcg_intelligence.validation.pokemon import valid_quantity
from tcg_intelligence.validation.portfolio import COHORT_POLICY, PLACEMENT_LIMIT

CARD_METRICS = ("C1-001", "C1-002", "C1-003")
SET_METRICS = ("C2-002", "C2-001", "ADOPT-02")
METRICS = CARD_METRICS + SET_METRICS


@dataclass(frozen=True, slots=True)
class AdoptionQuery:
    """Select a metric, half-open UTC scheduled-date range and result dimensions."""

    metric: str
    start: date
    end: date
    game: str = "PTCG"
    format: str | None = "STANDARD"
    mode: str | None = "online"
    set_code: str | None = None
    collector_number: str | None = None
    period: Literal["total", "week", "month"] = "total"
    top: int = 20

    def __post_init__(self) -> None:
        if (
            self.metric not in METRICS
            or self.end <= self.start
            or self.period not in {"total", "week", "month"}
            or not 1 <= self.top <= 100
            or self.mode not in {None, "online", "in_person", "unknown"}
            or any(
                value is not None and not value.strip()
                for value in (self.game, self.format, self.set_code, self.collector_number)
            )
        ):
            raise ValueError("Invalid metric, cohort filters, period or result limit.")
        if self.collector_number is not None and (
            self.set_code is None or self.metric not in CARD_METRICS
        ):
            raise ValueError("Collector number requires a set code and a printing metric.")


@dataclass(slots=True)
class _Counts:
    events: int = 0
    standings: int = 0
    available: int = 0
    eligible: int = 0
    printing_decks: int = 0
    set_decks: int = 0
    known_set_copies: int = 0
    known_printing_copies: int = 0
    all_copies: int = 0
    completion: Counter = field(default_factory=Counter)
    printing_copies: Counter = field(default_factory=Counter)
    printing_inclusion: Counter = field(default_factory=Counter)
    set_inclusion: Counter = field(default_factory=Counter)
    set_copies: Counter = field(default_factory=Counter)
    assessable_printing_copies: Counter = field(default_factory=Counter)
    by_mode_format: dict = field(default_factory=lambda: defaultdict(Counter))

    def deck(self, cards: list[Document]) -> None:
        self.eligible += 1
        sets, printings = set(), set()
        for row in cards:
            count = row["quantity"]
            code, number = row.get("set_code"), row.get("collector_number")
            self.all_copies += count
            if _known(code):
                sets.add(code)
                self.set_copies[code] += count
                self.known_set_copies += count
                if _known(number):
                    key = (code, number)
                    self.assessable_printing_copies[key] += count
                    self.known_printing_copies += count
                    printings.add(key)
        if all(_known(row.get("set_code")) for row in cards):
            self.set_decks += 1
            self.set_inclusion.update(sets)
        if all(
            _known(row.get("set_code")) and _known(row.get("collector_number")) for row in cards
        ):
            self.printing_decks += 1
            self.printing_inclusion.update(printings)
            for row in cards:
                self.printing_copies[row["set_code"], row["collector_number"]] += row["quantity"]

    def sample(self) -> Document:
        return {
            "events": self.events,
            "standings": self.standings,
            "available_decklists": self.available,
            "eligible_decks": self.eligible,
            "unavailable_decklists": self.standings - self.available,
            "available_but_ineligible": self.available - self.eligible,
            "printing_assessable_decks": self.printing_decks,
            "set_assessable_decks": self.set_decks,
            "known_set_copies": self.known_set_copies,
            "known_printing_copies": self.known_printing_copies,
            "all_eligible_copies": self.all_copies,
            "decklist_coverage": self.available / self.standings if self.standings else None,
            "completion_status": dict(self.completion),
            "coverage_by_mode_format": [
                {
                    "mode": mode,
                    "format": fmt,
                    "standings": values["standings"],
                    "available_decklists": values["available"],
                    "events": values["events"],
                }
                for (mode, fmt), values in sorted(self.by_mode_format.items())
            ],
        }


def _known(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _weekly_or_monthly_boundary(day: date, period: str) -> date:
    if period == "week":
        return day - timedelta(days=day.weekday())
    return day.replace(day=1)


def _windows(query: AdoptionQuery) -> dict[date, date]:
    if query.period == "total":
        return {query.start: query.end}
    window = _weekly_or_monthly_boundary(query.start, query.period)
    windows = {}
    while window < query.end:
        following = (
            window + timedelta(days=7)
            if query.period == "week"
            else (window.replace(day=28) + timedelta(days=4)).replace(day=1)
        )
        windows[max(window, query.start)] = min(following, query.end)
        window = following
    return windows


def _scheduled_date(value: object) -> date | None:
    if not isinstance(value, datetime):
        return None
    # PyMongo returns naive UTC by default.
    return (value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)).date()


def _qualifies(deck: Document, cards: list[Document]) -> bool:
    return (
        deck.get("structural_status") == "valid"
        and deck.get("quantity_completeness") == "complete"
        and deck.get("size_status") == "expected"
        and valid_quantity(deck.get("expected_size"))
        and bool(cards)
        and all(valid_quantity(card.get("quantity")) for card in cards)
        and sum(card["quantity"] for card in cards) == deck["expected_size"]
    )


def _read_group(database: MongoDatabase, group: Document, counts: _Counts) -> None:
    token = {
        "observation_group_id": group["_id"],
        "ingestion_batch_id": group["ingestion_batch_id"],
    }
    standing = {
        row["_id"]
        for row in database.standings.find({**token, "decklist_state": "present"}, {"_id": 1})
    }
    standing_count = database.standings.count_documents(token)
    snapshot = group["tournament"]
    counts.events += 1
    counts.standings += standing_count
    counts.available += len(standing)
    counts.completion[group["completion_status"]] += 1
    counts.by_mode_format[
        snapshot.get("event_mode") or "unknown", snapshot.get("format_id") or "unknown"
    ].update(
        events=1,
        standings=standing_count,
        available=len(standing),
    )
    decks = list(
        database.decks.find(
            token,
            {
                "standing_id": 1,
                "structural_status": 1,
                "quantity_completeness": 1,
                "size_status": 1,
                "expected_size": 1,
            },
        )
    )
    by_deck = defaultdict(list)
    for row in database.deck_cards.find(
        token,
        {
            "_id": 0,
            "deck_id": 1,
            "quantity": 1,
            "set_code": 1,
            "collector_number": 1,
        },
    ):
        by_deck[row["deck_id"]].append(row)
    for deck in decks:
        cards = by_deck[deck["_id"]]
        if deck["standing_id"] in standing and _qualifies(deck, cards):
            counts.deck(cards)


def _row(metric: str, counts: _Counts, code: str, number: str | None) -> Document:
    key = (code, number)
    if metric == "C1-001":
        numerator, denominator = counts.printing_inclusion[key], counts.printing_decks
    elif metric == "C1-002":
        numerator, denominator = counts.printing_copies[key], None
    elif metric == "C1-003":
        numerator, denominator = counts.printing_copies[key], counts.printing_inclusion[key]
    elif metric == "C2-002":
        numerator, denominator = counts.set_inclusion[code], counts.set_decks
    elif metric == "C2-001":
        numerator, denominator = counts.set_copies[code], counts.known_set_copies
    else:
        quantities = sorted(
            (
                (collector, amount)
                for (set_code, collector), amount in counts.assessable_printing_copies.items()
                if set_code == code
            ),
            key=lambda item: (-item[1], item[0]),
        )
        numerator = sum(amount for _, amount in quantities[:5])
        denominator = sum(amount for _, amount in quantities)
    value = numerator / denominator if denominator else None
    if denominator is None and counts.printing_decks:
        value = numerator
    return {
        "metric_id": metric,
        "set_code": code,
        "collector_number": number,
        "numerator": numerator,
        "denominator": denominator,
        "value": value,
        "status": "available" if value is not None else "undefined",
        "unit": "copies"
        if metric == "C1-002"
        else "copies_per_deck"
        if metric == "C1-003"
        else "proportion",
    }


def adoption_snapshot(
    database: MongoDatabase,
    query: AdoptionQuery,
    *,
    as_of: datetime | None = None,
    acquisition_id: str | None = None,
    portfolio_coverage: dict[str, Document] | None = None,
) -> Document:
    """Collect unranked counts before applying entity filters or result limits."""
    if portfolio_coverage is not None and not acquisition_id:
        raise ValueError("Portfolio analytics require a named portfolio acquisition.")
    windows = _windows(query)
    buckets = {start: _Counts() for start in windows}
    evidence = defaultdict(list)
    availability = defaultdict(list)
    coverage_by_period: dict[date, Counter[str]] = defaultdict(Counter)
    selector = {"acquisition_id": acquisition_id} if acquisition_id else {}
    if portfolio_coverage is not None:
        selector["portfolio"] = True
    for group in select_observations(database, as_of=as_of, **selector):
        snapshot = group["tournament"]
        day = _scheduled_date(snapshot.get("scheduled_start_at"))
        if (
            group["provider"] != PROVIDER
            or group["game"] != query.game
            or day is None
            or not query.start <= day < query.end
            or query.format is not None
            and snapshot.get("format_id") != query.format
            or query.mode is not None
            and snapshot.get("event_mode") != query.mode
        ):
            continue
        start = (
            query.start
            if query.period == "total"
            else max(_weekly_or_monthly_boundary(day, query.period), query.start)
        )
        before_standings = buckets[start].standings
        _read_group(database, group, buckets[start])
        if portfolio_coverage is not None:
            scoped = portfolio_coverage.get(group["_id"])
            retained = buckets[start].standings - before_standings
            if (
                scoped is None
                or retained > PLACEMENT_LIMIT
                or scoped.get("qualifying_top64") != retained
                or scoped.get("standings_sha256")
                != group.get("evidence", {}).get("standings", {}).get("sha256")
            ):
                raise ValueError("Published standings disagree with the portfolio cohort evidence.")
            coverage_by_period[start].update(
                {key: value for key, value in scoped.items() if type(value) is int}
            )
            coverage_by_period[start]["events_with_reported_participants"] += (
                scoped.get("reported_participants") is not None
            )
        observed = group.get("observed_at")
        availability[start].append(
            observed if not observed or observed.tzinfo else observed.replace(tzinfo=UTC)
        )
        evidence[start].append(
            {
                "observation_group_id": group["_id"],
                "ingestion_batch_id": group["ingestion_batch_id"],
                "acquisition_run_id": group["acquisition_run_id"],
            }
        )

    periods = []
    for start, counts in buckets.items():
        periods.append(
            {
                "start": start.isoformat(),
                "end_exclusive": windows[start].isoformat(),
                "sample": counts.sample(),
                **(
                    {"portfolio_coverage": dict(coverage_by_period[start])}
                    if portfolio_coverage is not None
                    else {}
                ),
                "evidence": evidence[start],
                "counts": counts,
                "available_at": max(availability[start])
                if availability[start] and all(availability[start])
                else None,
            }
        )
    return {
        "filters": {
            **asdict(query),
            "start": query.start.isoformat(),
            "end": query.end.isoformat(),
            "as_of": as_of.isoformat() if as_of else None,
            "acquisition_id": acquisition_id,
        },
        "provider": PROVIDER,
        "observation_basis": "latest verified published group per tournament",
        "cohort_policy": COHORT_POLICY
        if portfolio_coverage is not None
        else "published-observations",
        "periods": periods,
        "limitations": [
            "Observed published deck composition. Completion and legality may be unknown.",
            "Set and printing identity are source-scoped. The cohort does not measure sales or ownership.",
            "Deck and attribution coverage may differ across event modes and periods.",
        ],
    }


def query_adoption(
    database: MongoDatabase,
    query: AdoptionQuery,
    *,
    as_of: datetime | None = None,
    acquisition_id: str | None = None,
    portfolio_coverage: dict[str, Document] | None = None,
) -> Document:
    """Calculate adoption for one selected published group per event and UTC time slice."""
    snapshot = adoption_snapshot(
        database,
        query,
        as_of=as_of,
        acquisition_id=acquisition_id,
        portfolio_coverage=portfolio_coverage,
    )
    printing = query.metric in CARD_METRICS
    keys = set()
    for period in snapshot["periods"]:
        counts = period["counts"]
        if printing:
            keys.update(counts.printing_copies)
        else:
            keys.update((code, None) for code in counts.set_copies)
    if query.set_code and (not printing or query.collector_number is not None):
        keys.add((query.set_code, query.collector_number))
    keys = {
        key
        for key in keys
        if (
            (query.set_code is None or key[0] == query.set_code)
            and (query.collector_number is None or key[1] == query.collector_number)
        )
    }
    for period in snapshot["periods"]:
        period.pop("available_at")
        counts = period.pop("counts")
        rows = [_row(query.metric, counts, *key) for key in keys]
        rows.sort(
            key=lambda row: (
                row["value"] is None,
                -(row["value"] or 0),
                row["set_code"],
                row["collector_number"] or "",
            )
        )
        period["results"] = rows[: query.top]
    return snapshot
