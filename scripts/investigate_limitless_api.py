"""Collect and inspect a bounded sample from the documented Limitless Play API."""

import argparse
import csv
import hashlib
import json
import logging
import re
import time
from collections import Counter
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx

BASE = "https://play.limitlesstcg.com/api"
ROOT = Path(__file__).resolve().parents[1]
BUDGET = 40
MAX_SAMPLE = 10
LOG = logging.getLogger(__name__)
Record = dict[str, Any]


class InvestigationError(RuntimeError):
    """The experiment cannot safely continue."""


def write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def validate(value: Any, shape: type) -> Any:
    if not isinstance(value, shape) or (
        shape is list and any(not isinstance(row, dict) for row in value)
    ):
        raise ValueError(f"Expected {shape.__name__} of API records")
    return value


def reject_non_json_number(value: str) -> None:
    raise ValueError(f"Invalid JSON number {value}")


class Experiment:
    """Track requests and original response bytes for a single local run."""

    def __init__(
        self,
        client: httpx.Client,
        raw: Path,
        manifest: Record,
        cache: Path | None = None,
        interval: float = 1.0,
    ) -> None:
        self.client = client
        self.raw = raw
        self.manifest = manifest
        self.cache = cache
        self.interval = interval
        self.requests: list[Record] = manifest["requests"]
        self.cache_manifest = (
            json.loads((cache / "manifest.json").read_text(encoding="utf-8")) if cache else None
        )
        self.last_request = None

    def get(
        self,
        endpoint: str,
        file: str,
        shape: type,
        params: Record | None = None,
    ) -> Any:
        url = str(httpx.URL(f"{BASE}{endpoint}", params=params))
        target = self.raw / file
        if self.cache is not None:
            assert self.cache_manifest is not None
            entries = [
                row
                for row in self.cache_manifest["requests"]
                if row["url"] == url and row.get("file") == file and row.get("sha256")
            ]
            if not entries:
                raise InvestigationError(f"No validated cached response for {url}")
            entry = entries[-1]
            body = (self.cache / file).read_bytes()
            if hashlib.sha256(body).hexdigest() != entry["sha256"]:
                raise InvestigationError(f"Cached response hash mismatch for {url}")
            result = validate(json.loads(body, parse_constant=reject_non_json_number), shape)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
            self.requests.append(dict(entry, cached=True, cache_run=self.cache.name))
            return result

        for attempt in range(2):
            if len(self.requests) >= BUDGET:
                raise InvestigationError("40-request budget exhausted")
            if self.last_request is not None:
                time.sleep(max(0, self.interval - (time.monotonic() - self.last_request)))
            entry = {
                "url": url,
                "params": params or {},
                "status": None,
                "utc": datetime.now(UTC).isoformat(),
                "rate_limits": {},
                "outcome": "failed",
                "file": None,
                "sha256": None,
            }
            self.requests.append(entry)
            self.last_request = time.monotonic()
            try:
                response = self.client.get(url)
                entry["status"] = response.status_code
                entry["rate_limits"] = {
                    key: value
                    for key, value in response.headers.items()
                    if "ratelimit" in key.lower() or key.lower() == "retry-after"
                }
                LOG.info("%s %s %s", response.status_code, url, entry["rate_limits"])
                if (
                    response.status_code in {500, 502, 503, 504}
                    and attempt == 0
                    and "retry-after" not in response.headers
                ):
                    entry["error"] = "Transient server error"
                    continue
                response.raise_for_status()
                media = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if media != "application/json" and not media.endswith("+json"):
                    raise ValueError(f"Expected JSON content type, got {media!r}")
                result = validate(response.json(parse_constant=reject_non_json_number), shape)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(response.content)
                entry.update(
                    outcome="success",
                    file=file,
                    sha256=hashlib.sha256(response.content).hexdigest(),
                )
                return result
            except (httpx.HTTPError, ValueError) as error:
                entry["error"] = str(error)
                raise InvestigationError(f"{url}: {error}") from error
        raise AssertionError("Request loop did not return or raise")


def discover(experiment: Experiment, limit: int) -> list[Record]:
    games = experiment.get("/games", "games.json", list)
    ptcg = next((game for game in games if game.get("id") == "PTCG"), None)
    if ptcg is None or ptcg.get("name") != "Pokémon TCG":
        raise InvestigationError("Game catalog did not confirm the PTCG mapping")
    experiment.manifest["game"] = ptcg
    records = experiment.get(
        "/tournaments",
        "tournaments.json",
        list,
        {"game": "PTCG", "limit": limit},
    )
    dates = [parse_date(record.get("date")) for record in records]
    experiment.manifest["scheduled_start_descending"] = (
        all(left >= right for left, right in pairwise(dates))
        if all(date is not None for date in dates) and dates
        else None
    )
    ids = Counter(record.get("id") for record in records if isinstance(record.get("id"), str))
    experiment.manifest["duplicate_discovery_ids"] = sorted(
        key for key, count in ids.items() if count > 1
    )
    selected = {}
    for record in records:
        tournament_id = record.get("id")
        if (
            record.get("game") == "PTCG"
            and isinstance(tournament_id, str)
            and re.fullmatch(r"[a-zA-Z0-9_-]+", tournament_id)
        ):
            selected.setdefault(tournament_id, record)
    return list(selected.values())[:limit]


def parse_date(value: Any) -> datetime | None:
    if isinstance(value, str):
        try:
            date = datetime.fromisoformat(value)
            return date if date.tzinfo is not None else None
        except ValueError:
            pass
    return None


def tournament_details(experiment: Experiment, tournament_id: str) -> Record:
    return experiment.get(
        f"/tournaments/{tournament_id}/details",
        f"tournament_details/{tournament_id}.json",
        dict,
    )


def tournament_standings(experiment: Experiment, tournament_id: str) -> list[Record]:
    return experiment.get(
        f"/tournaments/{tournament_id}/standings",
        f"standings/{tournament_id}.json",
        list,
    )


def top16(standings: list[Record]) -> list[Record]:
    """Keep integral JSON numbers in range and preserve duplicates and source values."""
    return sorted(
        (row for row in standings if valid_placement(row.get("placing")) and row["placing"] <= 16),
        key=lambda row: row["placing"],
    )


MISSING = object()


def field_value(record: Record, path: str) -> Any:
    value = record
    for part in path.split("."):
        if not isinstance(value, dict):
            return MISSING
        value = value.get(part, MISSING)
    return value


def field_paths(record: Record, prefix: str = "") -> set[str]:
    paths = set()
    for key, value in record.items():
        path = f"{prefix}{key}"
        paths.add(path)
        if isinstance(value, dict) and key != "decklist":
            paths.update(field_paths(value, f"{path}."))
    return paths


def coverage(entity: str, rows: list[Record], expected: str) -> list[Record]:
    paths = set(expected.split()).union(*(field_paths(row) for row in rows))
    result = []
    for path in sorted(paths):
        values = [field_value(row, path) for row in rows]
        types = {type(value).__name__ for value in values if value is not MISSING}
        non_null = sum(value is not MISSING and value is not None for value in values)
        result.append(
            {
                "entity_type": entity,
                "json_field_path": path,
                "observed_data_types": ", ".join(sorted(types)),
                "applicable_records": len(rows),
                "non_null_values": non_null,
                "missing_values": sum(v is MISSING for v in values),
                "explicit_null_values": sum(v is None for v in values),
                "coverage_pct": round(100 * non_null / len(rows), 2) if rows else None,
                "notes": "Absent or non-object parent counts as missing" if "." in path else "",
            }
        )
    return result


CARD_GROUPS = ("pokemon", "trainer", "energy")
TOURNAMENT_FIELDS = (
    "id game format name date players organizer.id organizer.name platform isOnline "
    "country city venue phases decklists isPublic status endTime"
)


def inspect_decklist(value: Any) -> tuple[list[Record], int | None]:
    if not isinstance(value, dict):
        return [], None
    groups = [value.get(group) for group in CARD_GROUPS]
    cards = [
        card
        for group in groups
        if isinstance(group, list)
        for card in group
        if isinstance(card, dict)
    ]
    if (
        not all(
            isinstance(group, list) and all(isinstance(card, dict) for card in group)
            for group in groups
        )
        or not cards
        or not all(type(card.get("count")) is int and card["count"] > 0 for card in cards)
    ):
        return cards, None
    return cards, sum(card["count"] for card in cards)


def write_csv(path: Path, rows: list[Record], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_jsonl(path: Path, rows: list[Record]) -> None:
    with path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


def inspect_run(raw: Path, interim: Path, manifest: Record) -> Record:
    detail_rows: list[Record] = []
    all_standings: list[Record] = []
    top_rows: list[Record] = []
    decks: list[Record] = []
    cards: list[Record] = []
    phases: list[Record] = []
    tournaments: list[Record] = []
    fields = TOURNAMENT_FIELDS.split()
    metric_fields = [
        "standings_count",
        "expected_top16",
        "top16_count",
        "available_decklists",
        "missing_decklists",
        "complete_60_card_decklists",
        "duplicate_placements",
        "missing_placements",
        "invalid_placements",
        "participant_count_mismatch",
        "unknown_deck_totals",
        "standard_non_60_decklists",
    ]
    for identifier in manifest["selected_tournament_ids"]:
        details_path = raw / "tournament_details" / f"{identifier}.json"
        standings_path = raw / "standings" / f"{identifier}.json"
        if not details_path.exists() or not standings_path.exists():
            continue
        details = json.loads(details_path.read_text(encoding="utf-8"))
        standings = json.loads(standings_path.read_text(encoding="utf-8"))
        detail_rows.append(details)
        if isinstance(details.get("phases"), list):
            phases.extend(phase for phase in details["phases"] if isinstance(phase, dict))
        all_standings.extend(standings)
        eligible = top16(standings)
        positions = Counter(row["placing"] for row in eligible)
        players = details.get("players")
        known_players = type(players) is int and players >= 0
        expected = min(16, players) if known_players else None
        available = complete = unknown_totals = non_60 = 0
        for index, row in enumerate(eligible, start=1):
            decklist = row.get("decklist")
            deck_cards, total = inspect_decklist(decklist)
            identity = {"tournament_id": identifier, "sample_row": index, "placing": row["placing"]}
            top_rows.append(
                {
                    **identity,
                    **{
                        field: row[field] for field in ("country", "record", "deck") if field in row
                    },
                    "decklist_available": bool(deck_cards),
                }
            )
            if not deck_cards:
                continue
            available += 1
            complete += total == 60
            unknown_totals += total is None
            non_60 += details.get("format") == "STANDARD" and total is not None and total != 60
            cards.extend(deck_cards)
            decks.append({**identity, "card_count": total, "decklist": decklist})
        summary_row = {}
        for field in fields:
            value = field_value(details, field)
            summary_row[field] = (
                None
                if value is MISSING
                else json.dumps(value, ensure_ascii=False)
                if isinstance(value, (list, dict))
                else value
            )
        tournaments.append(
            {
                **summary_row,
                "standings_count": len(standings),
                "expected_top16": expected,
                "top16_count": len(eligible),
                "available_decklists": available,
                "missing_decklists": len(eligible) - available,
                "complete_60_card_decklists": complete,
                "duplicate_placements": sorted(
                    pos for pos, count in positions.items() if count > 1
                ),
                "missing_placements": sorted(set(range(1, expected + 1)) - positions.keys())
                if expected is not None
                else None,
                "invalid_placements": sum(
                    not valid_placement(row.get("placing")) for row in standings
                ),
                "participant_count_mismatch": players != len(standings) if known_players else None,
                "unknown_deck_totals": unknown_totals,
                "standard_non_60_decklists": non_60,
            }
        )
    write_csv(interim / "tournaments_summary.csv", tournaments, fields + metric_fields)
    write_jsonl(interim / "top16_standings.jsonl", top_rows)
    write_jsonl(interim / "decklist_samples.jsonl", decks)
    observed = (
        coverage("tournament_details", detail_rows, TOURNAMENT_FIELDS)
        + coverage("phase", phases, "phase type rounds mode")
        + coverage(
            "standings",
            all_standings,
            "placing country record.wins record.losses record.ties deck.id deck.name decklist",
        )
        + coverage("top16_card", cards, "count name set number id price")
    )
    write_csv(interim / "field_coverage.csv", observed, list(observed[0]))
    stats = {
        key: sum(row[key] for row in tournaments)
        if tournaments and all(row[key] is not None for row in tournaments)
        else None
        for key in (
            "players",
            "expected_top16",
            "top16_count",
            "available_decklists",
            "missing_decklists",
            "complete_60_card_decklists",
            "invalid_placements",
            "participant_count_mismatch",
            "unknown_deck_totals",
            "standard_non_60_decklists",
        )
    }
    summary = {
        **stats,
        "run_id": manifest["run_id"],
        "sample_label": manifest["sample_label"],
        "collection_timestamp_utc": manifest["collection_timestamp_utc"],
        "requested_tournaments": manifest["requested_tournaments"],
        "retrieved_tournaments": len(tournaments),
        "online": sum(row["isOnline"] is True for row in tournaments) if tournaments else None,
        "in_person": sum(row["isOnline"] is False for row in tournaments) if tournaments else None,
        "unknown_event_mode": sum(type(row["isOnline"]) is not bool for row in tournaments)
        if tournaments
        else None,
        "verified_geography": None,
        "tournaments_with_location_fields": sum(
            any(
                isinstance(row[key], str) and row[key].strip()
                for key in ("country", "city", "venue")
            )
            for row in tournaments
        )
        if tournaments
        else None,
        "decklist_coverage_pct": round(100 * len(decks) / len(top_rows), 2) if top_rows else None,
        "unique_card_names": len(
            {card["name"] for card in cards if isinstance(card.get("name"), str)}
        )
        if cards
        else None,
        "unique_set_number_pairs": len(
            {
                (card["set"], card["number"])
                for card in cards
                if isinstance(card.get("set"), str) and isinstance(card.get("number"), str)
            }
        )
        if cards
        else None,
        "card_rows": len(cards) if decks else None,
        "duplicate_discovery_ids": manifest.get("duplicate_discovery_ids"),
        "scheduled_start_descending": manifest.get("scheduled_start_descending"),
        "tournaments": tournaments,
        "http_attempts": sum(not entry.get("cached") for entry in manifest["requests"]),
        "http_failures": [entry for entry in manifest["requests"] if entry["outcome"] == "failed"],
        "rate_limits": [
            entry["rate_limits"] for entry in manifest["requests"] if entry["rate_limits"]
        ],
        "error": manifest.get("error"),
    }
    write_json(interim / "investigation_summary.json", summary)
    return summary


def valid_placement(value: Any) -> bool:
    return type(value) in (int, float) and value >= 1 and value % 1 == 0


def collect(limit: int, reuse_run: str | None) -> tuple[Path, Path, Record]:
    if not 1 <= limit <= MAX_SAMPLE:
        raise ValueError(f"Sample size must be between 1 and {MAX_SAMPLE}")
    now = datetime.now(UTC)
    run_id = f"{now:%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}"
    raw_root = ROOT / "data/raw/limitless"
    raw = raw_root / run_id
    interim = ROOT / "data/interim/limitless" / run_id
    raw.mkdir(parents=True)
    interim.mkdir(parents=True)
    manifest = {
        "run_id": run_id,
        "source": "Limitless Play",
        "api_base_url": BASE,
        "collection_timestamp_utc": now.isoformat() if reuse_run is None else None,
        "run_timestamp_utc": now.isoformat(),
        "source_run": reuse_run,
        "requested_tournaments": limit,
        "selected_tournament_ids": [],
        "sample_label": "Latest returned PTCG entries in API order; completion unverified",
        "requests": [],
    }
    try:
        with httpx.Client(
            timeout=30,
            headers={
                "User-Agent": "tcg-intelligence/0.1 (Phase 0.2.1 local research)",
                "Accept": "application/json",
            },
        ) as client:
            experiment = Experiment(
                client, raw, manifest, raw_root / reuse_run if reuse_run else None
            )
            if experiment.cache_manifest is not None:
                manifest["collection_timestamp_utc"] = experiment.cache_manifest[
                    "collection_timestamp_utc"
                ]
            tournaments = discover(experiment, limit)
            manifest["selected_tournament_ids"] = [row["id"] for row in tournaments]
            for tournament in tournaments:
                identifier = tournament["id"]
                details = tournament_details(experiment, identifier)
                if details.get("id") != identifier or details.get("game") != "PTCG":
                    raise InvestigationError(f"Unexpected tournament identity for {identifier}")
                tournament_standings(experiment, identifier)
    except (InvestigationError, OSError, ValueError, KeyError) as error:
        manifest["error"] = str(error)
        LOG.error("%s", error)
    finally:
        manifest["successful_responses"] = sum(
            entry["outcome"] == "success" for entry in manifest["requests"]
        )
        manifest["failed_requests"] = sum(
            entry["outcome"] == "failed" for entry in manifest["requests"]
        )
        write_json(raw / "manifest.json", manifest)
    inspect_run(raw, interim, manifest)
    return raw, interim, manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, choices=range(1, MAX_SAMPLE + 1), default=10)
    parser.add_argument("--reuse-run", help="Replay an existing local run with matching parameters")
    args = parser.parse_args()
    if args.reuse_run and not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}", args.reuse_run):
        parser.error("--reuse-run must be a run ID")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    raw, interim, manifest = collect(args.limit, args.reuse_run)
    LOG.info("Run %s. Raw directory %s. Interim directory %s.", manifest["run_id"], raw, interim)
    return int("error" in manifest or len(manifest["selected_tournament_ids"]) < args.limit)


if __name__ == "__main__":
    raise SystemExit(main())
