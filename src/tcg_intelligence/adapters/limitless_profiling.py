"""Reproducible, local profiling of archived Limitless logical records."""

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from tcg_intelligence.profiling import (
    EACH,
    ProfilingLimits,
    discover_candidate_keys,
    discover_schema,
    evaluate_relationship,
    profile_fields,
    serialize_path,
)

from .limitless import (
    CARD_GROUPS,
    Acquisition,
    Record,
    SourceRecord,
    extract_records,
    load_acquisition,
)

ENDPOINTS = {
    "games": "/games",
    "listings": "/tournaments",
    "details": "/tournaments/{id}/details",
    "standings": "/tournaments/{id}/standings",
    "decklists": "/tournaments/{id}/standings",
    "cards": "/tournaments/{id}/standings",
}

# Archived documentation describes these paths. Other paths are discovered from evidence.
DOCUMENTED = {
    "games": "id name formats platforms metagame",
    "listings": "id game format name date players",
    "details": "id game format name date players organizer organizer.id organizer.name organizer.logo "
    "platform decklists multideck isPublic isOnline phases bannedCards specialRules",
    "standings": "player name country placing record record.wins record.losses record.ties "
    "decklist deck deck.id deck.name deck.icons decklists decks drop",
    "decklists": "",
    "cards": "",
}
PHASE_FIELDS = tuple(("phases", EACH, name) for name in ("phase", "type", "rounds", "mode"))

# Candidate names, types and units. These are never used to rewrite a source record.
MAPPINGS = {
    "games": {"id": ("source_game_id", "string", "Game code")},
    "listings": {"organizerId": ("source_organizer_id", "string", "Organizer identifier")},
    "details": {
        "organizer.id": ("source_organizer_id", "string", "Organizer identifier"),
        "organizer.name": ("organizer_name", "string", "Organizer label"),
        "isOnline": ("event_mode", "string", "True means online and false means in-person"),
        "platform": ("source_platform_id", "string", "Play platform code"),
        "decklists": ("submission_flag", "bool", "Tournament-level flag, not player coverage"),
        "phases": ("phases", "array", "Configured structure, not progression"),
        "isPublic": ("is_public", "bool", "Source visibility flag"),
        "multideck": ("multideck_raw", "bool", "Preserve source flag; slot semantics unverified"),
    },
    "standings": {
        "player": ("source_player_id", "string", "Restricted source identifier"),
        "name": ("player_display_name", "string", "Restricted display label; omit from MVP"),
        "country": ("player_country", "string", "Player-selected country, not venue"),
        "placing": ("placement", "int", "Rank with finality unverified"),
        "drop": ("drop_raw", "int", "Source drop marker; semantics unverified"),
        "record.wins": ("record.wins", "int", "Reported wins"),
        "record.losses": ("record.losses", "int", "Reported losses"),
        "record.ties": ("record.ties", "int", "Reported ties"),
        "deck.id": ("source_archetype_id", "string", "Source archetype identifier"),
        "deck.name": ("archetype_label", "string", "Source archetype label"),
        "decklist": ("decklist_state", "string", "Derived coverage state, with source pointer"),
    },
    "cards": {
        "name": ("card_name", "string", "Source card label"),
        "set": ("source_set_code", "string", "Provider/game-scoped set code"),
        "number": ("source_collector_number", "string", "Exact source collector-number string"),
        "count": ("quantity", "int", "Reported card copies"),
    },
}
TOURNAMENT_FIELDS = {
    "id": ("source_tournament_id", "string", "Source tournament identifier"),
    "game": ("source_game_id", "string", "Source game code"),
    "format": ("source_format_id", "string", "Game-scoped format code"),
    "name": ("tournament_name", "string", "Source tournament title"),
    "date": ("scheduled_start_at", "datetime", "Scheduled start, not actual start"),
    "players": (
        "reported_participant_count",
        "int",
        "Reported participants, not observed standings",
    ),
}
MAPPINGS["listings"].update(TOURNAMENT_FIELDS)
MAPPINGS["details"].update(TOURNAMENT_FIELDS)
UNOBSERVED = {
    "details": (
        "actual_start_at",
        "completed_at",
        "registration_state",
        "completion_status",
        "venue_location",
        "round_progression",
        "cancellation_status",
    ),
    "standings": ("source_standing_id",),
    "decklists": ("source_decklist_id", "source_decklist_version"),
    "cards": ("source_card_entry_id", "canonical_printing_id", "market_price"),
}
KPI_REFERENCES = {
    "source_tournament_id": ["B1-001"],
    "reported_participant_count": ["B1-002", "B3-002"],
    "source_format_id": ["B3-001", "B3-002"],
    "event_mode": ["B3-004"],
    "placement": ["B4-003", "B4-004", "B5-001", "B5-002"],
    "source_archetype_id": ["B4-002", "B4-007"],
    "decklist_state": ["C8-001"],
    "quantity": ["C1-002", "C1-008", "C2-001"],
    "source_set_code": ["C2-001", "C2-002"],
    "source_collector_number": ["C1-001"],
}


def _object(value: Any) -> Record:
    return value if isinstance(value, dict) else {}


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _printing(card: Any) -> tuple[str, str] | None:
    fields = _object(card)
    if _text(fields.get("set")) and _text(fields.get("number")):
        return fields["set"], fields["number"]
    return None


def _valid_rank(value: Any, cutoff: int | None = None) -> bool:
    return type(value) is int and value >= 1 and (cutoff is None or value <= cutoff)


def deck_diagnostic(standing: Record) -> tuple[str, int | None]:
    """Classify a source deck node and count copies only when quantities are usable."""
    if "decklist" not in standing:
        return "missing", None
    content = standing["decklist"]
    if content is None:
        return "null", None
    if not isinstance(content, dict):
        return "invalid", None
    if not content:
        return "empty", None
    if not all(
        isinstance(content.get(category), list)
        and all(isinstance(item, dict) for item in content[category])
        for category in CARD_GROUPS
    ) or not all(
        isinstance(items, list) and all(isinstance(item, dict) for item in items)
        for items in content.values()
    ):
        return "invalid", None
    entries = [item for items in content.values() for item in items]
    if not entries:
        return "empty", None
    usable_quantity = all(type(item.get("count")) is int and item["count"] > 0 for item in entries)
    total = sum(item["count"] for item in entries) if usable_quantity else None
    complete_cards = all(
        _printing(item) is not None and _text(item.get("name")) for item in entries
    )
    return ("valid" if usable_quantity and complete_cards else "incomplete"), total


def _source_value(record: Any, path: str) -> Any:
    value = record
    for key in path.split("."):
        value = _object(value).get(key)
    return value


def source_conflicts(collections: dict[str, list[SourceRecord]]) -> list[Record]:
    """Compare equivalent fields only where both endpoints provide non-null values."""
    details = {row.value["id"]: row for row in collections["details"]}
    fields = [
        ("name", "name"),
        ("game", "game"),
        ("format", "format"),
        ("date", "date"),
        ("players", "players"),
        ("organizerId", "organizer.id"),
        ("isOnline", "isOnline"),
        ("platform", "platform"),
        ("status", "status"),
    ]
    results = []
    for left, right in fields:
        shared = conflicts = 0
        references = []
        for listing in collections["listings"]:
            detail = details.get(listing.value.get("id"))
            if detail is None:
                continue
            a, b = _source_value(listing.value, left), _source_value(detail.value, right)
            if a is None or b is None:
                continue
            shared += 1
            if type(a) is not type(b) or a != b:
                conflicts += 1
                references.append(
                    {
                        "listing": asdict(listing.lineage),
                        "detail": asdict(detail.lineage),
                    }
                )
        results.append(
            {
                "listing_path": left,
                "detail_path": right,
                "comparable_pairs": shared,
                "conflicts": conflicts,
                "evidence_refs": references,
            }
        )
    return results


def _coverage(collections: dict[str, list[SourceRecord]]) -> list[Record]:
    details = {row.value["id"]: row.value for row in collections["details"]}
    cards_by_standing: dict[str, Counter[str]] = defaultdict(Counter)
    for row in collections["cards"]:
        card = _object(row.value)
        coverage = cards_by_standing[row.standing_id]
        coverage["entries"] += 1
        coverage["set_codes"] += _text(card.get("set"))
        coverage["collector_numbers"] += _text(card.get("number"))
        coverage["source_card_ids"] += _text(card.get("id"))
    groups: dict[tuple[str, str, str], list[SourceRecord]] = defaultdict(list)
    for standing in collections["standings"]:
        tournament = details[standing.lineage.tournament_id]
        mode = {True: "online", False: "in_person"}.get(tournament.get("isOnline"), "unknown")
        count = tournament.get("players")
        bucket = (
            "unknown"
            if type(count) is not int or count < 0
            else "1–15"
            if count < 16
            else "16–31"
            if count < 32
            else "32+"
        )
        dimensions = [
            ("all", "all"),
            ("mode", mode),
            ("format", tournament.get("format") or "unknown"),
            ("tournament", standing.lineage.tournament_id),
            ("size", bucket),
        ]
        for grain, value in dimensions:
            groups[grain, value, "all"].append(standing)
            for cutoff in (8, 16, 32):
                if _valid_rank(standing.value.get("placing"), cutoff):
                    groups[grain, value, f"top{cutoff}"].append(standing)
    report = []
    for (grain, value, cohort), rows in sorted(groups.items()):
        states: Counter[str] = Counter()
        totals: Counter[int] = Counter()
        card_fields: Counter[str] = Counter()
        standard_available = standard_size = valid_ranks = player = archetype = 0
        tournament_ids = {row.lineage.tournament_id for row in rows}
        for row in rows:
            card_fields.update(cards_by_standing.get(row.lineage.snapshot_record_id, {}))
            state, total = deck_diagnostic(row.value)
            states[state] += 1
            valid_ranks += _valid_rank(row.value.get("placing"))
            player += _text(row.value.get("player"))
            archetype += _text(_object(row.value.get("deck")).get("id"))
            if details[row.lineage.tournament_id].get("format") == "STANDARD" and state in {
                "valid",
                "incomplete",
            }:
                standard_available += 1
                standard_size += total == 60
            if total is not None:
                totals[total] += 1
        available = states["valid"] + states["incomplete"]
        report.append(
            {
                "dimension": grain,
                "group": value,
                "cohort": cohort,
                "observed_standings": len(rows),
                "tournaments": len(tournament_ids),
                "tournaments_with_location": sum(
                    any(_text(details[key].get(name)) for name in ("country", "city", "venue"))
                    for key in tournament_ids
                ),
                "deck_states": {
                    state: states[state]
                    for state in ("missing", "null", "empty", "invalid", "incomplete", "valid")
                },
                "available_decklists": available,
                "unavailable_decklists": len(rows) - available,
                "decklist_availability": available / len(rows),
                "standard_available_decklists": standard_available,
                "standard_60_card_decklists": standard_size,
                "quantity_totals": dict(sorted(totals.items())),
                "valid_placements": valid_ranks,
                "player_ids_present": player,
                "archetype_ids_present": archetype,
                "card_entries": card_fields["entries"],
                "card_set_codes_present": card_fields["set_codes"],
                "card_collector_numbers_present": card_fields["collector_numbers"],
                "source_card_ids_present": card_fields["source_card_ids"],
            }
        )
    return report


def _identity(cards: list[SourceRecord]) -> tuple[Record, list[Record]]:
    names: dict[str, set[tuple[str, str, str]]] = defaultdict(set)
    labels: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    counts: Counter[tuple[Any, ...]] = Counter()
    categories: Counter[str] = Counter()
    attributed = card_names = set_codes = numbers = source_ids = quantities = 0
    for row in cards:
        value = _object(row.value)
        categories[row.category] += 1
        card_names += _text(value.get("name"))
        set_codes += _text(value.get("set"))
        numbers += _text(value.get("number"))
        source_ids += _text(value.get("id"))
        quantities += type(value.get("count")) is int and value["count"] > 0
        printing = _printing(value)
        if printing is None:
            continue
        attributed += 1
        key = (row.lineage.game, *printing)
        counts[row.parent_id, *key] += 1
        labels[key]
        if _text(value.get("name")):
            names[value["name"]].add(key)
            labels[key].add(value["name"])
    return {
        "card_entry_count": len(cards),
        "category_counts": dict(sorted(categories.items())),
        "source_printing_complete_entries": attributed,
        "card_names_present": card_names,
        "set_codes_present": set_codes,
        "collector_numbers_present": numbers,
        "source_card_ids_present": source_ids,
        "positive_integer_quantities": quantities,
        "unique_source_printings": len(labels),
        "unique_attributed_names": len(names),
        "names_with_multiple_printings": sum(len(values) > 1 for values in names.values()),
        "printings_with_multiple_names": sum(len(values) > 1 for values in labels.values()),
        "within_deck_duplicate_printing_groups": sum(count > 1 for count in counts.values()),
        "within_deck_duplicate_printing_excess": sum(count - 1 for count in counts.values()),
        "decks_with_duplicate_printings": len(
            {key[0] for key, count in counts.items() if count > 1}
        ),
    }, [
        {"provider": "limitless_play", "game": game, "set": code, "number": number}
        for game, code, number in sorted(labels)
    ]


def _key_inputs(collections: dict[str, list[SourceRecord]]) -> dict[str, list[Record]]:
    return {
        entity: [
            {
                "snapshot_id": row.lineage.snapshot_record_id,
                "parent": row.parent_id,
                "tournament": row.lineage.tournament_id,
                "provider": row.lineage.provider,
                "game": row.lineage.game,
                "position": row.lineage.position,
                "category": row.category,
                **{
                    name: _object(row.value)[name]
                    for name in (
                        "id",
                        "player",
                        "placing",
                        "set",
                        "number",
                    )
                    if name in _object(row.value)
                },
            }
            for row in rows
        ]
        for entity, rows in collections.items()
    }


def _keys_and_joins(
    records: dict[str, list[Record]],
    limits: ProfilingLimits,
) -> tuple[list[Record], list[Record]]:
    keys = []
    for entity, fields in {
        "listings": ("id", "provider", "game"),
        "details": ("id", "provider", "game"),
        "standings": ("id", "tournament", "player", "placing", "snapshot_id"),
        "decklists": ("id", "parent", "snapshot_id"),
        "cards": ("id", "parent", "category", "position", "snapshot_id", "set", "number"),
        "source_printings": ("set", "number"),
    }.items():
        result = discover_candidate_keys(
            records[entity],
            candidate_fields=[(name,) for name in fields],
            collection_id=entity,
            limits=limits,
        ).to_dict()
        result["collection"] = entity
        result["stability"] = "One acquisition; identity stability across runs is unverified."
        result["derived_fields"] = [
            name
            for name in fields
            if name
            in {"provider", "game", "tournament", "parent", "category", "position", "snapshot_id"}
        ]
        keys.append(result)
    joins = []
    for parent, child, left, right, basis in (
        ("listings", "details", ("id",), ("id",), "source_provided"),
        ("details", "standings", ("id",), ("tournament",), "extraction_derived"),
        ("standings", "decklists", ("snapshot_id",), ("parent",), "extraction_derived"),
        ("decklists", "cards", ("snapshot_id",), ("parent",), "extraction_derived"),
        (
            "source_printings",
            "cards",
            ("set", "number"),
            ("set", "number"),
            "derived_catalog_same_run",
        ),
    ):
        result = evaluate_relationship(
            records[parent],
            records[child],
            parent_fields=tuple((name,) for name in left),
            child_fields=tuple((name,) for name in right),
            parent_collection_id=parent,
            child_collection_id=child,
            limits=limits,
        ).to_dict()
        joins.append({"evidence_basis": basis, **result})
    return keys, joins


def _expected(entity: str) -> tuple[tuple, ...]:
    known = tuple(tuple(path.split(".")) for path in DOCUMENTED[entity].split())
    return (*known, *PHASE_FIELDS) if entity == "details" else known


def _field_dictionary(entity: str, discovery: Any) -> list[Record]:
    expected = set(_expected(entity))
    rows = []
    for schema, missingness in zip(discovery.schema, discovery.missingness, strict=True):
        dotted = ".".join(step if isinstance(step, str) else "[*]" for step in schema.path)
        name, kind, meaning = MAPPINGS.get(entity, {}).get(dotted, (None, None, None))
        observed = schema.observed_occurrences > 0
        documented = schema.path in expected
        sensitive = entity == "standings" and dotted in {"player", "name", "country"}
        common = entity in {"details", "listings"} and dotted in TOURNAMENT_FIELDS | {
            "organizerId": None
        }
        transformation = {
            "datetime": "Parse an aware ISO 8601 timestamp to UTC; preserve the original.",
            "int": "Validate native integer and field-specific range; preserve null and absence.",
        }.get(kind, "Preserve exact source value and type pending contract verification.")
        if dotted in {"organizer.id", "organizerId"}:
            transformation = "Convert the source integer to an exact namespace-scoped string."
        elif dotted == "isOnline":
            transformation = "Map true/false to online/in-person; preserve unknown."
        elif dotted == "decklist":
            transformation = "Classify availability from the source node and retain lineage."
        unit = {
            "reported_participant_count": "participants",
            "quantity": "copies",
            "placement": "rank",
        }.get(name)
        rows.append(
            {
                "entity": entity,
                "endpoint": ENDPOINTS[entity],
                "record_relative_path": serialize_path(schema.path),
                "observed_native_types": dict(schema.type_histogram),
                "presence_count": schema.observed_occurrences,
                "applicable_opportunities": missingness.applicable_opportunities,
                "missing_count": missingness.absent_count,
                "explicit_null_count": missingness.explicit_null_count,
                "non_null_coverage": missingness.coverage_rate,
                "candidate_normalized_field": name,
                "proposed_bson_type": kind,
                "meaning": meaning or "Source structure; verify semantics before mapping.",
                "unit": unit,
                "identity_role": {
                    "source_tournament_id": "provider and game scoped candidate",
                    "source_player_id": "restricted tournament/player candidate component",
                    "source_collector_number": "printing candidate component",
                    "source_set_code": "printing candidate component",
                    "placement": "analytical rank, not a stable identifier",
                }.get(name),
                "transformation": transformation,
                "privacy": "restricted" if sensitive else "local source evidence",
                "precedence": "Prefer detail, fallback to listing for absent supported values."
                if common
                else None,
                "domain": "C" if entity in {"decklists", "cards"} else "B",
                "related_kpis": KPI_REFERENCES.get(name, []),
                "evidence_status": "documented_and_observed"
                if documented and observed
                else "documented_not_observed"
                if documented
                else "observed_only",
                "open_questions": "Requiredness and semantics beyond this one acquisition are unverified.",
            }
        )
    for name in UNOBSERVED.get(entity, ()):
        rows.append(
            {
                "entity": entity,
                "endpoint": ENDPOINTS[entity],
                "record_relative_path": None,
                "observed_native_types": {},
                "presence_count": 0,
                "applicable_opportunities": None,
                "missing_count": None,
                "explicit_null_count": None,
                "non_null_coverage": None,
                "candidate_normalized_field": name,
                "proposed_bson_type": "datetime"
                if name.endswith("_at")
                else "object"
                if name == "venue_location"
                else "decimal"
                if name == "market_price"
                else "string",
                "meaning": "Potential normalized attribute without a verified source field.",
                "unit": None,
                "identity_role": None,
                "transformation": None,
                "privacy": "requires review",
                "precedence": None,
                "domain": "C" if entity in {"decklists", "cards"} else "B",
                "related_kpis": [],
                "evidence_status": "external_required"
                if name in {"canonical_printing_id", "market_price"}
                else "unverified",
                "open_questions": "Confirm authorized evidence and source semantics.",
            }
        )
    return rows


def _summary(
    acquisition: Acquisition,
    collections: dict[str, list[SourceRecord]],
    coverage: list[Record],
    identity: Record,
) -> tuple[Record, list[Record]]:
    details = collections["details"]
    participant_counts = [row.value.get("players") for row in details]
    valid_counts = all(type(value) is int and value >= 0 for value in participant_counts)
    top16 = next(
        (row for row in coverage if (row["dimension"], row["cohort"]) == ("all", "top16")), {}
    )
    top_ids = {
        row.lineage.snapshot_record_id
        for row in collections["standings"]
        if _valid_rank(row.value.get("placing"), 16)
    }
    top_cards = [row for row in collections["cards"] if row.standing_id in top_ids]
    top_card_identity, _ = _identity(top_cards)
    standing_counts = Counter(row.lineage.tournament_id for row in collections["standings"])
    grouped_ranks: Counter[tuple[Any, Any]] = Counter()
    exact_rows: Counter[tuple[str, str]] = Counter()
    for row in collections["standings"]:
        rank = row.value.get("placing")
        if _valid_rank(rank):
            grouped_ranks[row.lineage.tournament_id, rank] += 1
        exact_rows[row.lineage.file, json.dumps(row.value, sort_keys=True, ensure_ascii=True)] += 1
    expected_ranks_by_event = defaultdict(set)
    for identifier, rank in grouped_ranks:
        expected_ranks_by_event[identifier].add(rank)
    missing_top_positions = sum(
        len(
            set(range(1, min(16, row.value["players"]) + 1))
            - expected_ranks_by_event[row.value["id"]]
        )
        for row in details
        if type(row.value.get("players")) is int and row.value["players"] >= 0
    )
    scheduled_after_collection = 0
    collection_time = datetime.fromisoformat(acquisition.acquired_at)
    for row in details:
        value = row.value.get("date")
        try:
            scheduled = datetime.fromisoformat(value) if _text(value) else None
        except ValueError:
            scheduled = None
        scheduled_after_collection += (
            scheduled is not None
            and scheduled.utcoffset() is not None
            and scheduled > collection_time
        )
    historical = {
        "tournaments": len(details),
        "online": sum(row.value.get("isOnline") is True for row in details),
        "in_person": sum(row.value.get("isOnline") is False for row in details),
        "participants": sum(participant_counts) if valid_counts else None,
        "expected_top16": sum(min(count, 16) for count in participant_counts)
        if valid_counts
        else None,
        "observed_top16": top16.get("observed_standings", 0),
        "available_top16_decks": top16.get("available_decklists", 0),
        "unavailable_top16_decks": top16.get("unavailable_decklists", 0),
        "top16_60_card_decks": top16.get("quantity_totals", {}).get(60, 0),
        "top16_card_entries": len(top_cards),
        "top16_distinct_card_names": len(
            {
                _object(row.value)["name"]
                for row in top_cards
                if _text(_object(row.value).get("name"))
            }
        ),
        "top16_distinct_set_number_pairs": top_card_identity["unique_source_printings"],
    }
    summary = {
        "entity_counts": {name: len(rows) for name, rows in collections.items()},
        "source_printing_count": identity["unique_source_printings"],
        "historical_recount": historical,
        "completion_verified": 0,
        "completion_unknown": len(details),
        "scheduled_after_collection": scheduled_after_collection,
        "participant_standing_count_mismatches": sum(
            row.value.get("players") != standing_counts[row.value["id"]] for row in details
        ),
        "duplicate_valid_rank_groups": sum(count > 1 for count in grouped_ranks.values()),
        "missing_expected_top16_positions": missing_top_positions,
        "duplicate_listing_id_excess": len(collections["listings"])
        - len({row.value.get("id") for row in collections["listings"]}),
        "exact_duplicate_standing_excess": sum(count - 1 for count in exact_rows.values()),
    }
    all_standings = next(
        (row for row in coverage if (row["dimension"], row["cohort"]) == ("all", "all")), {}
    )
    issues = [
        {
            "rule": "completion_evidence",
            "severity": "high",
            "affected": len(details),
            "denominator": len(details),
            "finding": "No independently verified completion evidence.",
        },
        {
            "rule": "decklist_availability",
            "severity": "high",
            "affected": all_standings.get("unavailable_decklists", 0),
            "denominator": len(collections["standings"]),
            "finding": "Availability varies by mode and rank; missingness mechanism unverified.",
        },
        {
            "rule": "venue_geography",
            "severity": "medium",
            "affected": sum(
                not any(_text(row.value.get(name)) for name in ("country", "city", "venue"))
                for row in details
            ),
            "denominator": len(details),
            "finding": "Player country cannot substitute for venue.",
        },
        {
            "rule": "placement_coverage",
            "severity": "medium",
            "affected": len(collections["standings"]) - all_standings.get("valid_placements", 0),
            "denominator": len(collections["standings"]),
            "finding": "Unusable ranks remain in full standings.",
        },
    ]
    return summary, issues


def _write(path: Path, payload: Any) -> None:
    if path.suffix == ".jsonl":
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            for row in payload:
                stream.write(json.dumps(row, ensure_ascii=True, allow_nan=False) + "\n")
    else:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(payload, ensure_ascii=True, allow_nan=False, indent=2) + "\n")


def profile_acquisition(
    raw_root: Path,
    interim_root: Path,
    run_id: str,
    limits: ProfilingLimits | None = None,
) -> Path:
    """Verify, profile and write a new local report directory for an archived run."""
    started = datetime.now(UTC)
    limits = limits if limits is not None else ProfilingLimits()
    acquisition = load_acquisition(raw_root, run_id)
    collections = extract_records(acquisition)
    coverage = _coverage(collections)
    identity, printings = _identity(collections["cards"])
    all_printing_keys = {
        (row["provider"], row["game"], row["set"], row["number"]) for row in printings
    }
    identity["provider_game_set_number_catalog_distinct"] = len(all_printing_keys)
    identity["game_set_number_catalog_distinct"] = len({key[1:] for key in all_printing_keys})
    identity["set_number_catalog_distinct"] = len({key[2:] for key in all_printing_keys})
    card_rows = collections["cards"]
    card_positions = {(row.parent_id, row.category, row.lineage.position) for row in card_rows}
    identity["deck_category_position_distinct"] = len(card_positions)
    identity["deck_category_position_duplicate_excess"] = len(card_rows) - len(card_positions)
    key_inputs = _key_inputs(collections)
    key_inputs["source_printings"] = printings
    keys, joins = _keys_and_joins(key_inputs, limits)
    conflicts = source_conflicts(collections)
    summary, issues = _summary(acquisition, collections, coverage, identity)
    summary["source_conflicts"] = sum(row["conflicts"] for row in conflicts)
    summary["completion_warning"] = (
        "Source completion is unverified. Top cohorts are observed ranks."
    )
    summary["authority"] = "One bounded acquisition. No population inference or final-result KPI."
    profile_id = f"{started:%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}"
    summary["profile_run_id"] = profile_id
    summary["acquisition_run_id"] = run_id
    schemas = []
    missingness = []
    statistics = []
    dictionary = []
    limits_report = []
    for entity, rows in collections.items():
        result = profile_fields(
            (row.value for row in rows), expected_paths=_expected(entity), limits=limits
        )
        context = {
            "profile_run_id": profile_id,
            "entity_id": entity,
            "cohort_id": "all",
            "evidence_refs": sorted({row.lineage.file for row in rows}),
        }
        schemas.extend(
            {**context, "shape_fingerprint": result.discovery.shape_fingerprint, **item.to_dict()}
            for item in result.discovery.schema
        )
        missingness.extend({**context, **item.to_dict()} for item in result.discovery.missingness)
        statistics.extend({**context, **item.to_dict()} for item in result.fields)
        dictionary.extend(
            {**context, **item} for item in _field_dictionary(entity, result.discovery)
        )
        if not result.complete:
            limits_report.append(
                {
                    "scope": entity,
                    "structural_limit": asdict(result.discovery.limit_event)
                    if result.discovery.limit_event
                    else None,
                    "incomplete_paths": [
                        serialize_path(item.path) for item in result.fields if not item.complete
                    ],
                }
            )
    root_profiles = []
    for snapshot in acquisition.snapshots:
        result = discover_schema([snapshot.payload], limits=limits)
        records = snapshot.payload if isinstance(snapshot.payload, list) else [snapshot.payload]
        record_shape = discover_schema(records, limits=limits)
        root_profiles.append(
            {
                "profile_run_id": profile_id,
                "entity_id": snapshot.entity,
                "cohort_id": "snapshot_root",
                "evidence_refs": [snapshot.lineage.file],
                "root_kind": type(snapshot.payload).__name__,
                "record_path": serialize_path((EACH,))
                if isinstance(snapshot.payload, list)
                else [],
                "logical_record_count": len(records),
                "record_shape_fingerprint": record_shape.shape_fingerprint,
                **result.to_dict(),
            }
        )
        if not (result.complete and record_shape.complete):
            limits_report.append(
                {
                    "scope": snapshot.lineage.file,
                    "root_complete": result.complete,
                    "records_complete": record_shape.complete,
                }
            )
    summary["profile_limits"] = limits_report
    summary["complete"] = not limits_report and all(row["complete"] for row in keys + joins)
    summary["incomplete_key_collections"] = [
        row["collection"] for row in keys if not row["complete"]
    ]
    summary["incomplete_relationships"] = sum(not row["complete"] for row in joins)
    summary["http_status_counts"] = dict(
        Counter(str(status) for status in acquisition.request_statuses)
    )
    summary["response_count"] = len(acquisition.snapshots)
    artifacts = {
        "discovered_schemas.jsonl": schemas,
        "missingness_profiles.jsonl": missingness,
        "field_statistics.jsonl": statistics,
        "endpoint_structures.jsonl": root_profiles,
        "field_dictionary.jsonl": dictionary,
        "candidate_keys.jsonl": keys,
        "candidate_relationships.jsonl": joins,
        "join_coverage.jsonl": [
            {
                "evidence_basis": entry["evidence_basis"],
                "complete": entry["complete"],
                "profile_run_id": profile_id,
                **relationship,
            }
            for entry in joins
            for relationship in entry["relationships"]
        ],
        "record_lineage.jsonl": [
            {
                "profile_run_id": profile_id,
                "entity_id": entity,
                **asdict(row.lineage),
                "snapshot_record_id": row.lineage.snapshot_record_id,
                "parent_id": row.parent_id,
                "category": row.category,
            }
            for entity, rows in collections.items()
            for row in rows
        ],
        "tournament_coverage.jsonl": [row for row in coverage if row["dimension"] == "tournament"],
        "decklist_coverage.jsonl": coverage,
        "card_identity_profile.json": identity,
        "source_field_conflicts.jsonl": conflicts,
        "data_quality_issues.jsonl": issues,
        "profiling_summary.json": summary,
    }
    output_parent = interim_root.resolve() / run_id / "profiling"
    if output_parent.resolve() != output_parent or output_parent.is_relative_to(raw_root.resolve()):
        raise ValueError("Profiling outputs must be outside the acquisition tree and symlink-free.")
    output = output_parent / profile_id
    output.mkdir(parents=True, exist_ok=False)
    for name, payload in artifacts.items():
        _write(output / name, payload)

    # Recheck source evidence before marking this execution complete.
    inputs = []
    root = raw_root.resolve() / run_id
    for snapshot in acquisition.snapshots:
        source = snapshot.lineage
        if hashlib.sha256((root / source.file).read_bytes()).hexdigest() != source.sha256:
            raise ValueError("An input response changed during profiling.")
        inputs.append(
            {
                **asdict(source),
                "status": snapshot.status,
                "rate_header_names": snapshot.rate_headers,
            }
        )
    if (
        hashlib.sha256((root / "manifest.json").read_bytes()).hexdigest()
        != acquisition.manifest_sha256
    ):
        raise ValueError("The acquisition manifest changed during profiling.")
    _write(
        output / "profiling_manifest.json",
        {
            "contract_version": "limitless-local-profile/1.0",
            "profile_run_id": profile_id,
            "acquisition_run_id": run_id,
            "acquired_at": acquisition.acquired_at,
            "acquisition_run_timestamp": acquisition.run_timestamp,
            "started_at": started.isoformat(),
            "finished_at": datetime.now(UTC).isoformat(),
            "source_manifest_sha256": acquisition.manifest_sha256,
            "source_files": inputs,
            "selected_tournament_ids": acquisition.selected_ids,
            "request_statuses": acquisition.request_statuses,
            "limits": asdict(limits),
            "complete": summary["complete"],
            "input_hashes_reverified": True,
            "outputs": {
                name: {
                    "sha256": hashlib.sha256((output / name).read_bytes()).hexdigest(),
                    "rows": len(payload) if isinstance(payload, list) else 1,
                }
                for name, payload in artifacts.items()
            },
            "sharing_warning": "Detailed artifacts are local only. Paths and aggregates require privacy review.",
        },
    )
    return output
