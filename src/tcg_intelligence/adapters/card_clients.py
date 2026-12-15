"""Bounded read-only clients for the two documented card-adoption sources."""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from hashlib import sha256
from typing import Any

import httpx

from .limitless import BASE_URL, Record

TCGDEX = "https://api.tcgdex.net/v2/en"
TRANSIENT = {429, 500, 502, 503, 504}


class SourceReadError(ValueError):
    """Report a source failure without leaking request paths, bodies or credentials."""


class RequestBudgetError(SourceReadError):
    """The configured request budget or waiting allowance was exhausted."""


@dataclass(frozen=True, slots=True)
class Attempt:
    source: str
    operation: str
    status: int | None
    response_sha256: str | None = None


def _retry_delay(header: str | None, fallback: float) -> float:
    if header is None:
        return fallback
    if re.fullmatch(r"[0-9]{1,10}", header.strip()):
        return float(header)
    try:
        retry_at = parsedate_to_datetime(header)
        return max(0.0, (retry_at.astimezone(UTC) - datetime.now(UTC)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return fallback


def _quota_wait(headers: httpx.Headers) -> float | None:
    remaining = re.search(r"(?:^|;)\s*r=(\d+)", headers.get("ratelimit", ""))
    reset = re.search(r"(?:^|;)\s*t=(\d+)", headers.get("ratelimit", ""))
    if remaining and remaining[1] == "0":
        return float(reset[1]) if reset else 300
    if headers.get("x-ratelimit-remaining") == "0":
        return 300
    return None


class RequestBudget:
    """Account for each wire attempt and honor bounded server-directed waits."""

    def __init__(
        self,
        client: httpx.Client,
        *,
        maximum: int,
        timeout: float,
        retries: int = 2,
        max_wait: float = 300,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if (
            maximum < 1
            or not 1 <= timeout <= 120
            or not 0 <= retries <= 3
            or not 0 <= max_wait <= 300
        ):
            raise ValueError("Invalid request budget, timeout or retry policy.")
        self.client = client
        self.maximum = maximum
        self.timeout = timeout
        self.retries = retries
        self.max_wait = max_wait
        self.sleep = sleep
        self.attempts: list[Attempt] = []
        self.remaining_wait: dict[str, float] = {}
        self.denied: set[str] = set()

    def get(
        self,
        source: str,
        operation: str,
        url: str,
        params: dict[str, str | int] | None = None,
        *,
        with_digest: bool = False,
    ) -> Any:
        """Read a JSON endpoint using explicit timeout, budget and no redirects."""
        if source in self.denied:
            raise SourceReadError(f"{source} access stopped after a denied response.")
        for retry in range(self.retries + 1):
            if len(self.attempts) >= self.maximum:
                raise RequestBudgetError("Request budget exhausted.")
            wait = self.remaining_wait.get(source, 0)
            if wait > self.max_wait:
                raise RequestBudgetError(f"{source} wait exceeds the configured bound.")
            if wait:
                self.sleep(wait)
                self.remaining_wait.pop(source, None)
            try:
                response = self.client.get(
                    url, params=params, timeout=self.timeout, follow_redirects=False
                )
            except httpx.TransportError:
                self.attempts.append(Attempt(source, operation, None))
                if retry == self.retries:
                    raise SourceReadError(f"{source} {operation} transport failed.") from None
                self.remaining_wait[source] = 2.0**retry
                continue
            status = response.status_code
            digest = sha256(response.content).hexdigest() if status == 200 else None
            self.attempts.append(Attempt(source, operation, status, digest))
            if status in {401, 403, 451}:
                self.denied.add(source)
            quota = _quota_wait(response.headers)
            if quota is not None:
                self.remaining_wait[source] = quota
            if status == 200:
                try:
                    payload = response.json()
                    return (payload, digest) if with_digest else payload
                except ValueError:
                    raise SourceReadError(f"{source} {operation} returned invalid JSON.") from None
            if status not in TRANSIENT:
                raise SourceReadError(f"{source} {operation} returned HTTP {status}.")
            delay = _retry_delay(response.headers.get("retry-after"), 2.0**retry)
            self.remaining_wait[source] = max(delay, self.remaining_wait.get(source, 0))
            if retry == self.retries:
                raise SourceReadError(f"{source} {operation} returned HTTP {status}.")
        raise AssertionError("Retry loop exhausted.")


def _records(value: Any) -> list[Record]:
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise SourceReadError("Unexpected source list shape.")
    return value


def _object(value: Any) -> Record:
    if not isinstance(value, dict):
        raise SourceReadError("Unexpected source object shape.")
    return value


def _segment(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", value):
        raise ValueError("Invalid source identifier.")
    return value


class LimitlessPlay:
    """Read the fixed Pokémon Standard discovery routes."""

    def __init__(self, budget: RequestBudget) -> None:
        self.budget = budget

    def listings(self, page: int, *, limit: int = 50) -> list[Record]:
        """Read one explicitly numbered listing page."""
        if page < 1 or not 1 <= limit <= 50:
            raise ValueError("Listing page or size is out of bounds.")
        return _records(
            self.budget.get(
                "Limitless",
                "listings",
                f"{BASE_URL}/tournaments",
                {
                    "game": "PTCG",
                    "format": "STANDARD",
                    "page": page,
                    "limit": limit,
                },
            )
        )

    def details(self, event_id: str) -> Record:
        """Read one tournament detail object."""
        return _object(
            self.budget.get(
                "Limitless", "details", f"{BASE_URL}/tournaments/{_segment(event_id)}/details"
            )
        )

    def standings(self, event_id: str) -> list[Record]:
        """Read standing rows for immediate in-memory minimization."""
        return _records(
            self.budget.get(
                "Limitless", "standings", f"{BASE_URL}/tournaments/{_segment(event_id)}/standings"
            )
        )

    def standings_with_digest(self, event_id: str) -> tuple[list[Record], str]:
        """Return transient standings and the exact response-body hash."""
        payload, digest = self.budget.get(
            "Limitless",
            "standings",
            f"{BASE_URL}/tournaments/{_segment(event_id)}/standings",
            with_digest=True,
        )
        return _records(payload), digest


class TCGdex:
    """Read catalog metadata from the English REST API."""

    def __init__(self, budget: RequestBudget) -> None:
        self.budget = budget

    def sets(self) -> list[Record]:
        """Read the English set index."""
        return _records(self.budget.get("TCGdex", "sets", f"{TCGDEX}/sets"))

    def set(self, set_id: str) -> Record:
        """Read a mapped set and its card inventory."""
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}(?:\.[0-9][a-z]?)?", set_id):
            raise ValueError("Invalid catalog set identifier.")
        return _object(self.budget.get("TCGdex", "set", f"{TCGDEX}/sets/{set_id}"))

    def card(self, card_id: str) -> Record:
        """Read an individual card when extra verification is necessary."""
        return _object(self.budget.get("TCGdex", "card", f"{TCGDEX}/cards/{_segment(card_id)}"))
