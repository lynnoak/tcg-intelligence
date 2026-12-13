"""Plan or inspect the focused Pokémon Standard pilot without storing responses."""

import argparse
import json
from dataclasses import asdict
from datetime import UTC, date, datetime
from uuid import uuid4

import httpx
from pydantic import ValidationError

from tcg_intelligence.adapters.card_clients import LimitlessPlay, RequestBudget, SourceReadError
from tcg_intelligence.adapters.card_sampling import ListingPlan, Pilot, PilotCheckpoint
from tcg_intelligence.config import Settings
from tcg_intelligence.validation.portfolio import (
    ARTIFACT_BUDGET_MIB,
    COHORT_POLICY,
    DECK_LIMIT,
    MONGODB_BUDGET_MIB,
    PLACEMENT_LIMIT,
    REQUEST_LIMIT,
)


def main() -> int:
    """Run explicit live discovery and optionally inspect the sampled events in memory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    window = parser.add_mutually_exclusive_group(required=True)
    window.add_argument("--start", type=date.fromisoformat, help="Inclusive UTC date")
    window.add_argument(
        "--portfolio-v1", type=date.fromisoformat, help="Exclusive Monday ending thirteen UTC weeks"
    )
    parser.add_argument(
        "--end", type=date.fromisoformat, help="Exclusive UTC date for a custom window"
    )
    parser.add_argument("--weekly", type=int)
    parser.add_argument("--maximum", type=int)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--max-pages", type=int, default=10)
    parser.add_argument("--request-budget", type=int)
    parser.add_argument(
        "--observe", action="store_true", help="Inspect details and online standings in memory"
    )
    args = parser.parse_args()
    try:
        settings = Settings()
        portfolio = args.portfolio_v1 is not None
        if portfolio:
            if any(value is not None for value in (args.end, args.weekly, args.maximum, args.seed)):
                raise ValueError("Portfolio Dataset v1 uses fixed dates, caps and seed.")
            pilot = Pilot.portfolio(args.portfolio_v1)
        else:
            if args.end is None:
                raise ValueError("Custom discovery requires an end date.")
            pilot = Pilot(
                args.start,
                args.end,
                args.weekly if args.weekly is not None else 10,
                args.maximum if args.maximum is not None else 300,
                args.seed if args.seed is not None else 2026,
            )
        plan = ListingPlan(pilot)
        budget_limit = (
            args.request_budget
            if args.request_budget is not None
            else (REQUEST_LIMIT if portfolio else 10)
        )
        if args.max_pages < 1 or (portfolio and budget_limit > REQUEST_LIMIT):
            raise ValueError("Invalid page or Portfolio Dataset v1 request limit.")
    except (ValueError, ValidationError):
        print("[ERROR] Invalid pilot date range, limits or settings.")
        return 2
    checkpoint = None
    stopped = None
    execution = uuid4().hex
    started = datetime.now(UTC)
    with httpx.Client(headers={"User-Agent": settings.http_user_agent}) as http:
        try:
            budget = RequestBudget(http, maximum=budget_limit, timeout=settings.http_timeout)
        except ValueError:
            print("[ERROR] Invalid request budget or timeout.")
            return 2
        api = LimitlessPlay(budget)
        try:
            plan.advance(api, pages=args.max_pages)
            if args.observe and plan.complete:
                checkpoint = PilotCheckpoint.from_plan(plan, top64=portfolio)
                checkpoint.observe(api, execution)
        except (SourceReadError, ValueError) as error:
            stopped = (
                str(error) if isinstance(error, SourceReadError) else "Invalid source evidence."
            )
    weekly = plan.weekly_summary()
    outcomes = checkpoint.weekly_summary() if checkpoint else {}
    for week, details in weekly.items():
        details.update(outcomes.get(week, {"uninspected": details["selected"]}))
        details.setdefault("uninspected", 0)
    print(
        json.dumps(
            {
                "execution_id": execution,
                "started_at_utc": started.isoformat(),
                "finished_at_utc": datetime.now(UTC).isoformat(),
                "start_window_utc": pilot.start.isoformat(),
                "end_window_exclusive_utc": pilot.end.isoformat(),
                "seed": pilot.seed,
                "cohort_policy": COHORT_POLICY if portfolio else "all-observed",
                "request_budget": budget_limit,
                "candidate_limit": pilot.maximum,
                "weekly_candidate_limit": pilot.weekly,
                "placement_limit": PLACEMENT_LIMIT if portfolio else None,
                "deck_limit": DECK_LIMIT if portfolio else None,
                "allocated_mongodb_budget_mib": MONGODB_BUDGET_MIB if portfolio else None,
                "artifact_budget_mib": ARTIFACT_BUDGET_MIB if portfolio else None,
                "weekly": weekly,
                "plan_complete": plan.complete,
                "next_page": plan.next_page,
                "duplicates": plan.duplicate_count,
                "requests": [asdict(attempt) for attempt in budget.attempts],
                "stop_reason": stopped,
                "standings_evidence": [
                    {
                        "source_event_id": event.source_id,
                        "scheduled_start": event.scheduled.isoformat(),
                        "sha256": outcome["standings_sha256"],
                        "placement_collisions": outcome["placement_collisions"],
                    }
                    for event in checkpoint.events
                    if "standings_sha256"
                    in (outcome := checkpoint.outcomes.get(event.source_id, {}))
                ]
                if portfolio and checkpoint
                else [],
            },
            indent=2,
        )
    )
    return int(stopped is not None or not plan.complete)


if __name__ == "__main__":
    raise SystemExit(main())
