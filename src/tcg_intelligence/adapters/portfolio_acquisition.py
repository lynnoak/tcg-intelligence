"""One bounded portfolio acquisition that keeps full standings in memory."""

from datetime import datetime
from pathlib import Path
from typing import Literal

from tcg_intelligence.storage.portfolio_evidence import (
    Candidate,
    Entry,
    Manifest,
    Observations,
    RequestEvidence,
    StandingEvidence,
    TournamentEvidence,
    write_evidence,
)
from tcg_intelligence.validation.pokemon import check_deck
from tcg_intelligence.validation.portfolio import REQUEST_LIMIT, select_top64

from .card_clients import LimitlessPlay, SourceReadError
from .card_sampling import Event, ListingPlan, Pilot, _cards, _listing
from .limitless import Record


def minimize_event(
    event: Event,
    detail: Record,
    standings: list[Record],
    *,
    listing_page: int,
    listing_sha256: str,
    detail_sha256: str,
    standings_sha256: str,
) -> TournamentEvidence:
    """Select Top 64, keep eligible cards, and classify discarded decklists."""
    if _listing(detail) != event or detail.get("isOnline") is not True:
        raise SourceReadError("Minimization requires the selected online Standard event.")
    selection = select_top64(standings)
    retained = []
    for offset in selection.positions:
        deck = standings[offset].get("decklist")
        check = check_deck("PTCG", "STANDARD", deck)
        cards = _cards(deck, require_identity=False)
        retained.append(
            StandingEvidence(
                source_offset=offset,
                deck_state="missing"
                if deck is None
                else "eligible"
                if cards is not None
                else "invalid",
                structurally_valid=check.structure == "valid" and not check.unknown_categories,
                cards=[Entry.model_validate(row) for row in cards or ()],
            )
        )
    reported = detail.get("players")
    return TournamentEvidence(
        source_event_id=event.source_id,
        scheduled_start=event.scheduled,
        reported_participants=reported if type(reported) is int and reported >= 0 else None,
        listing_page=listing_page,
        listing_sha256=listing_sha256,
        detail_sha256=detail_sha256,
        standings_sha256=standings_sha256,
        observed_standings=len(standings),
        missing_placements=selection.missing,
        invalid_placements=selection.invalid,
        out_of_range_placements=selection.out_of_range,
        placement_collisions={str(rank): count for rank, count in selection.collisions.items()},
        standings=retained,
    )


def acquire_portfolio(
    api: LimitlessPlay,
    pilot: Pilot,
    directory: Path,
    *,
    context: Literal["real", "synthetic"],
    acquisition_id: str,
    acquired_at: datetime,
    pages: int,
    summary: dict | None = None,
    labels: dict | None = None,
) -> tuple[Manifest, str | None]:
    """Discover once, minimize completed events, and retain an auditable completion decision."""
    if (
        pilot != Pilot.portfolio(pilot.end)
        or api.budget.maximum > REQUEST_LIMIT
        or api.budget.attempts
    ):
        raise ValueError(
            "Portfolio acquisition requires the fixed scope and a fresh bounded ledger."
        )
    if directory.exists() or directory.parent.resolve() != directory.parent:
        raise ValueError("Acquisition output must be a new local directory.")
    plan = ListingPlan(pilot)
    stop = None
    try:
        plan.advance(api, pages=pages)
    except SourceReadError as error:
        stop = str(error)
    if summary is not None:
        summary.update(plan.weekly_summary())
    listing_hashes = [
        attempt.response_sha256
        for attempt in api.budget.attempts
        if attempt.operation == "listings" and attempt.status == 200
    ]
    events = []
    candidates = []
    if plan.complete:
        for event in plan.select():
            page = plan.event_pages[event.source_id]
            digest = listing_hashes[page - 1]
            candidate = Candidate(
                source_event_id=event.source_id,
                scheduled_start=event.scheduled,
                outcome="uninspected",
                listing_page=page,
                listing_sha256=digest,
            )
            if stop is None:
                try:
                    detail = api.details(event.source_id)
                    detail_hash = api.budget.attempts[-1].response_sha256
                    if _listing(detail) != event:
                        outcome = "detail_changed"
                    elif detail.get("isOnline") is True:
                        standings, standings_hash = api.standings_with_digest(event.source_id)
                        events.append(
                            minimize_event(
                                event,
                                detail,
                                standings,
                                listing_page=page,
                                listing_sha256=digest,
                                detail_sha256=detail_hash,
                                standings_sha256=standings_hash,
                            )
                        )
                        if labels is not None:
                            for standing in events[-1].standings:
                                if standing.deck_state != "eligible":
                                    continue
                                deck = standings[standing.source_offset]["decklist"]
                                for category in deck.values():
                                    for card in category:
                                        if all(
                                            isinstance(card.get(k), str) and card[k].strip()
                                            for k in ("set", "number", "name")
                                        ):
                                            labels.setdefault(
                                                (card["set"], card["number"]), set()
                                            ).add(card["name"])
                        outcome = "observed"
                    else:
                        outcome = "in_person" if detail.get("isOnline") is False else "unknown_mode"
                    candidate = candidate.model_copy(
                        update={"outcome": outcome, "detail_sha256": detail_hash}
                    )
                except SourceReadError as error:
                    stop = str(error)
            candidates.append(candidate)
    complete = plan.complete and all(row.outcome != "uninspected" for row in candidates)
    ledger = [
        RequestEvidence(
            operation=row.operation, status=row.status, response_sha256=row.response_sha256
        )
        for row in api.budget.attempts
    ]
    manifest = write_evidence(
        directory,
        Observations(events=events),
        context=context,
        acquisition_id=acquisition_id,
        acquired_at=acquired_at,
        processed_at=acquired_at,
        start=pilot.start,
        end_exclusive=pilot.end,
        request_limit=api.budget.maximum,
        page_limit=pages,
        requests=ledger,
        candidates=candidates,
        discovery_complete=plan.complete,
        observation_complete=complete,
    )
    return manifest, stop or (
        None if complete else "Portfolio discovery or observation coverage is incomplete."
    )
