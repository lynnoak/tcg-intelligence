"""Map verified Limitless observations to canonical entities."""

from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, replace
from dataclasses import field as record_field
from datetime import datetime
from typing import Any

from tcg_intelligence.adapters.limitless import Acquisition, Lineage, SourceRecord, extract_records
from tcg_intelligence.models import Deck, DeckCard, SourceCardPrinting, Standing, Tournament
from tcg_intelligence.models.common import (
    BSON_INT_MAX,
    NORMALIZATION_VERSION,
    SCHEMA_VERSION,
    Disposition,
    Entity,
    Processing,
    SourceEvidence,
    TournamentObservation,
    ValidationIssue,
    identity,
)
from tcg_intelligence.models.entities import CategoryCounts
from tcg_intelligence.profiling import json_pointer
from tcg_intelligence.validation.pokemon import check_deck, valid_quantity
from tcg_intelligence.validation.portfolio import COHORT_POLICY, EVENT_LIMIT, select_top64

type Values = dict[str, Any]
type Check = Callable[[Any], bool]


class NormalizationFailure(ValueError):
    """Verified inputs cannot produce a coherent normalized batch."""

    def __init__(self, message: str, issues: list[ValidationIssue]) -> None:
        super().__init__(message)
        self.issues = issues


def _evidence(lineage: Lineage) -> SourceEvidence:
    return SourceEvidence(
        provider=lineage.provider,
        game=lineage.game,
        acquisition_run_id=lineage.run_id,
        snapshot_observation_id=lineage.snapshot_record_id,
        endpoint=lineage.endpoint,
        snapshot_path=lineage.file,
        sha256=lineage.sha256,
        pointer=lineage.pointer,
        acquired_at=datetime.fromisoformat(lineage.acquired_at),
    )


@dataclass(slots=True)
class _Row:
    kind: str
    identifier: str
    evidence: SourceEvidence
    processing: Processing
    issues: list[ValidationIssue]
    disposition: Disposition = "accepted"

    def note(
        self,
        code: str,
        path: str,
        explanation: str,
        *,
        error: bool = False,
        domain: bool = False,
        comparison: SourceEvidence | None = None,
        info: bool = False,
        source: SourceEvidence | None = None,
    ) -> None:
        disposition: Disposition = "quarantined" if error else "accepted_with_warnings"
        if not info and (error or self.disposition == "accepted"):
            self.disposition = disposition
        self.issues.append(
            ValidationIssue(
                code=code,
                severity="info" if info else "error" if error else "warning",
                entity=self.kind,
                observation_id=self.identifier,
                source_path=path,
                lineage=source if source is not None else self.evidence,
                explanation=explanation,
                stage="domain" if domain else "mapping",
                disposition=self.disposition,
                comparison=comparison,
            )
        )

    def common(self) -> Values:
        return {
            "id": self.identifier,
            "provider": self.evidence.provider,
            "game": self.evidence.game,
            "lineage": self.evidence,
            "processing": self.processing,
            "disposition": self.disposition,
        }


def _text(value: Any) -> bool:
    return type(value) is str and bool(value.strip())


def _count(value: Any) -> bool:
    return type(value) is int and 0 <= value <= BSON_INT_MAX


def _boolean(value: Any) -> bool:
    return type(value) is bool


def _map_fields(
    source: Values,
    rules: dict[str, tuple[str, Check]],
    row: _Row,
    prefix: str = "",
    evidence: SourceEvidence | None = None,
) -> Values:
    mapped = {}
    for key, (name, check) in rules.items():
        if key in source:
            value = source[key]
            if value is None or check(value):
                mapped[name] = value
            else:
                row.note(
                    "invalid_field_type",
                    f"{prefix}/{key}",
                    "The source value did not meet the normalized field contract.",
                    source=evidence,
                )
    return mapped


def _nested(
    data: Values,
    key: str,
    name: str,
    rules: dict[str, tuple[str, Check]],
    row: _Row,
) -> Values:
    if key not in data:
        return {}
    node = data[key]
    if node is None:
        return {name: None}
    if type(node) is dict:
        return {name: _map_fields(node, rules, row, f"/{key}")}
    row.note("invalid_nested_object", f"/{key}", "An object or explicit null was expected.")
    return {}


def _precedence(
    detail: Values, listing: Values, row: _Row, list_evidence: SourceEvidence
) -> Values:
    merged = {}
    for field in ("name", "format", "date", "players"):
        if field in detail:
            merged[field] = detail[field]
            if field in listing and (
                type(detail[field]) is not type(listing[field]) or detail[field] != listing[field]
            ):
                row.note(
                    "endpoint_field_conflict",
                    f"/{field}",
                    "The endpoints differ. Detail takes precedence; both observations remain traceable.",
                    comparison=list_evidence,
                )
        elif field in listing:
            merged[field] = listing[field]
    rules = {
        "name": ("name", _text),
        "format": ("format_id", _text),
        "players": ("reported_participant_count", _count),
    }
    mapped = _map_fields(detail, rules, row)
    mapped.update(
        _map_fields(
            listing,
            {key: rule for key, rule in rules.items() if key not in detail},
            row,
            evidence=list_evidence,
        )
    )
    if "date" in merged:
        timestamp = merged["date"]
        if timestamp is None:
            mapped["scheduled_start_at"] = None
        else:
            try:
                parsed = datetime.fromisoformat(timestamp) if isinstance(timestamp, str) else None
            except ValueError:
                parsed = None
            if parsed is not None and parsed.utcoffset() is not None:
                mapped["scheduled_start_at"] = parsed
            else:
                row.note(
                    "invalid_schedule",
                    "/date",
                    "Scheduled start must be an aware ISO timestamp.",
                    source=list_evidence if "date" not in detail else None,
                )
    return mapped


def _organizer(detail: Values, listing: Values, row: _Row, list_evidence: SourceEvidence) -> Values:
    if "organizer" in detail and detail["organizer"] is None:
        return {"organizer": None}
    organizer = detail.get("organizer", {})
    if type(organizer) is not dict:
        row.note("invalid_nested_object", "/organizer", "Organizer attributes require an object.")
        return {}
    if "organizer" not in detail and "organizerId" not in listing:
        return {}
    if (
        "id" in organizer
        and "organizerId" in listing
        and (
            type(organizer["id"]) is not type(listing["organizerId"])
            or organizer["id"] != listing["organizerId"]
        )
    ):
        row.note(
            "endpoint_field_conflict",
            "/organizer/id",
            "Organizer IDs differ across endpoints.",
            comparison=list_evidence,
        )
    values = _map_fields(organizer, {"name": ("name", _text)}, row, "/organizer")
    if "id" in organizer or "organizerId" in listing:
        oid = organizer["id"] if "id" in organizer else listing["organizerId"]
        if oid is None or _count(oid):
            values["source_organizer_id"] = str(oid) if oid is not None else None
        else:
            row.note(
                "invalid_organizer_id",
                "/organizer/id" if "id" in organizer else "/organizerId",
                "The organizer ID is not a native integer.",
                source=list_evidence if "id" not in organizer else None,
            )
    return {"organizer": values}


def _phases(detail: Values, row: _Row) -> Values:
    if "phases" not in detail:
        return {}
    nodes = detail["phases"]
    if nodes is None:
        return {"phases": None}
    if not isinstance(nodes, list) or not all(isinstance(node, dict) for node in nodes):
        row.note(
            "invalid_phase_structure", "/phases", "Phase configuration must be an array of objects."
        )
        return {}
    return {
        "phases": [
            _map_fields(
                node,
                {
                    "phase": ("number", _count),
                    "type": ("kind", _text),
                    "rounds": ("rounds", _count),
                    "mode": ("mode", _text),
                },
                row,
                f"/phases/{index}",
            )
            for index, node in enumerate(nodes)
        ]
    }


def _tournament(
    detail: SourceRecord,
    listing: SourceRecord,
    group: TournamentObservation,
    standing_count: int,
    row: _Row,
    *,
    full_standing_count: int | None = None,
) -> Tournament:
    data = detail.value
    values = _precedence(data, listing.value, row, group.listing)
    values.update(_organizer(data, listing.value, row, group.listing))
    values.update(_phases(data, row))
    values.update(
        _map_fields(
            data,
            {
                "platform": ("platform", _text),
                "isPublic": ("is_public", _boolean),
                "decklists": ("submission_flag", _boolean),
            },
            row,
        )
    )
    online = data.get("isOnline")
    mode = "online" if online is True else "in_person" if online is False else "unknown"
    if online is not None and mode == "unknown":
        row.note("invalid_event_mode", "/isOnline", "Event mode must be a native boolean.")
    reported = values.get("reported_participant_count")
    if reported is not None and reported != (
        standing_count if full_standing_count is None else full_standing_count
    ):
        row.note("participant_count_mismatch", "/players", "Reported and observed counts differ.")
    row.note(
        "completion_unknown",
        "",
        "Archived source evidence does not establish completion.",
        info=True,
    )
    return Tournament(
        **row.common(),
        **values,
        source_tournament_id=data["id"],
        observation_group_id=group.id,
        observed_standing_count=standing_count,
        event_mode=mode,
        completion_status="unknown",
    )


def _standing(
    source: SourceRecord,
    tournament: Tournament,
    state: str,
    row: _Row,
) -> Standing:
    values = _map_fields(
        source.value,
        {
            "placing": ("placement", valid_quantity),
            "drop": ("drop_marker", _count),
        },
        row,
    )
    values.update(
        _nested(
            source.value,
            "record",
            "record",
            {name: (name, _count) for name in ("wins", "losses", "ties")},
            row,
        )
    )
    values.update(
        _nested(
            source.value,
            "deck",
            "archetype",
            {
                "id": ("source_archetype_id", _text),
                "name": ("name", _text),
            },
            row,
        )
    )
    return Standing(
        **row.common(),
        **values,
        tournament_id=tournament.id,
        observation_group_id=tournament.observation_group_id,
        decklist_state=state,
    )


@dataclass(slots=True)
class NormalizedBatch:
    """A coherent set of entity documents, observation groups and diagnostics."""

    tournaments: list[Tournament] = record_field(default_factory=list)
    standings: list[Standing] = record_field(default_factory=list)
    decks: list[Deck] = record_field(default_factory=list)
    deck_cards: list[DeckCard] = record_field(default_factory=list)
    source_card_printings: list[SourceCardPrinting] = record_field(default_factory=list)
    groups: list[TournamentObservation] = record_field(default_factory=list)
    issues: list[ValidationIssue] = record_field(default_factory=list)
    extracted_counts: dict[str, int] = record_field(default_factory=dict)
    portfolio_coverage: dict[str, dict[str, Any]] = record_field(default_factory=dict)

    def collections(self) -> dict[str, list[Entity]]:
        """Return the five normalized grains, including quarantined observations."""
        return {
            "tournaments": self.tournaments,
            "standings": self.standings,
            "decks": self.decks,
            "deck_cards": self.deck_cards,
            "source_card_printings": self.source_card_printings,
        }


def _verify_identity(acquisition: Acquisition) -> None:
    issues = []
    listings = set()
    for shot in acquisition.snapshots:
        if shot.entity == "details" and isinstance(shot.payload, dict):
            rows = [(None, shot.payload)]
        elif shot.entity == "listings" and isinstance(shot.payload, list):
            rows = list(enumerate(shot.payload))
        else:
            continue
        for index, data in rows:
            if not isinstance(data, dict):
                continue  # The reader enforces root and element structure.
            source_id = data.get("id")
            expected = (
                acquisition.selected_ids
                if shot.entity == "listings"
                else (shot.lineage.tournament_id,)
            )
            duplicate = (
                shot.entity == "listings" and isinstance(source_id, str) and source_id in listings
            )
            if source_id not in expected or data.get("game") != acquisition.game or duplicate:
                lineage = (
                    replace(shot.lineage, pointer=json_pointer((index,)))
                    if index is not None
                    else shot.lineage
                )
                evidence = _evidence(lineage)
                issues.append(
                    ValidationIssue(
                        code="tournament_identity_conflict",
                        severity="critical",
                        entity="tournaments",
                        observation_id=evidence.snapshot_observation_id,
                        source_path="",
                        lineage=evidence,
                        explanation="Tournament identity is inconsistent or ambiguous.",
                        stage="integrity",
                        disposition="rejected",
                    )
                )
            if shot.entity == "listings" and isinstance(source_id, str):
                listings.add(source_id)
    if issues:
        raise NormalizationFailure(
            "Tournament identity conflict. No business records were normalized.", issues
        )


def _printing_id(provider: str, game: str, set_code: str, number: str) -> str:
    return identity("source-printing", provider, game, set_code, number)


def _card(
    source: SourceRecord,
    tournament: Tournament,
    deck_id: str,
    row: _Row,
    parent_quarantined: bool,
    duplicate: bool,
) -> DeckCard:
    if parent_quarantined:
        row.note(
            "quarantined_parent_deck",
            "",
            "The parent deck requires review.",
            error=True,
            domain=True,
        )
    values = {}
    if isinstance(source.value, dict):
        values = _map_fields(
            source.value,
            {
                "name": ("name", _text),
                "set": ("set_code", _text),
                "number": ("collector_number", _text),
            },
            row,
        )
        amount = source.value.get("count")
        if valid_quantity(amount):
            values["quantity"] = amount
        else:
            if "count" in source.value and amount is None:
                values["quantity"] = None
            row.note(
                "invalid_quantity",
                "/count",
                "Card quantity must be a positive native integer.",
                error=True,
                domain=True,
            )
        if any(values.get(name) is None for name in ("name", "set_code", "collector_number")):
            row.note(
                "incomplete_card_fields",
                "",
                "Card name or source-printing attribution is incomplete.",
                domain=True,
            )
    else:
        row.note(
            "invalid_card_node", "", "The card entry is not an object.", error=True, domain=True
        )
    if duplicate:
        row.note(
            "duplicate_source_printing_in_deck",
            "",
            "Repeated printing entries remain separate.",
            domain=True,
        )
    code = values.get("set_code")
    number = values.get("collector_number")
    if code is not None and number is not None and row.disposition != "quarantined":
        values["source_printing_id"] = _printing_id(
            tournament.provider, tournament.game, code, number
        )
    return DeckCard(
        **row.common(),
        **values,
        tournament_id=tournament.id,
        observation_group_id=tournament.observation_group_id,
        deck_id=deck_id,
        category=source.category,
        ordinal=source.lineage.position,
    )


def _card_key(source: SourceRecord) -> tuple[str, str] | None:
    value = source.value
    if isinstance(value, dict) and _text(value.get("set")) and _text(value.get("number")):
        return value["set"], value["number"]
    return None


def _normalize_deck(
    node: SourceRecord,
    entries: list[SourceRecord],
    tournament: Tournament,
    standing: Standing,
    processing: Processing,
    batch: NormalizedBatch,
) -> None:
    structure = check_deck(tournament.game, tournament.format_id, node.value)
    deck_id = identity("deck", standing.id, node.lineage.snapshot_record_id)
    row = _Row("decks", deck_id, _evidence(node.lineage), processing, batch.issues)
    if structure.structure == "invalid":
        row.note(
            "invalid_deck_structure",
            "",
            "The deck node does not satisfy category structure.",
            error=True,
            domain=True,
        )
    if structure.structure == "empty":
        row.note("empty_deck", "", "The present deck node contains no card entries.", domain=True)
    if structure.unknown_categories:
        row.note(
            "unexpected_card_category",
            "",
            "At least one category is outside the verified Pokémon categories.",
            domain=True,
        )
    counts = Counter(key for source in entries if (key := _card_key(source)) is not None)
    # Check the total before creating children so a quarantined deck does not yield loadable entries.
    quantities = [
        item.value["count"]
        for item in entries
        if isinstance(item.value, dict) and valid_quantity(item.value.get("count"))
    ]
    total = sum(quantities) if entries or structure.structure == "empty" else None
    if total is not None and total > BSON_INT_MAX:
        total = None
        row.note(
            "quantity_total_out_of_range",
            "",
            "The total quantity exceeds the BSON integer range.",
            error=True,
            domain=True,
        )
    cards = []
    for item in entries:
        identifier = identity("deck-card", deck_id, item.lineage.pointer)
        card_row = _Row("deck_cards", identifier, _evidence(item.lineage), processing, batch.issues)
        cards.append(
            _card(
                item,
                tournament,
                deck_id,
                card_row,
                row.disposition == "quarantined",
                counts[_card_key(item)] > 1,
            )
        )
    batch.deck_cards.extend(cards)
    if entries and (
        len(quantities) != len(entries)
        or any(
            card.name is None or card.collector_number is None or card.set_code is None
            for card in cards
        )
    ):
        row.note(
            "deck_card_fields_incomplete",
            "",
            "One or more card entries require review.",
            domain=True,
        )
    quantity_completeness = "not_assessable"
    if entries:
        quantity_completeness = (
            "complete"
            if (
                len(quantities) == len(entries)
                and structure.structure == "valid"
                and total is not None
            )
            else "incomplete"
        )
    size_status = "not_applicable" if structure.expected_size is None else "not_assessable"
    if (
        structure.expected_size is not None
        and quantity_completeness == "complete"
        and not structure.unknown_categories
    ):
        size_status = "expected" if total == structure.expected_size else "unexpected"
        if size_status == "unexpected":
            row.note(
                "unexpected_deck_size",
                "",
                "The total differs from the supported Standard expectation.",
                domain=True,
            )
    entry_counts = Counter(card.category for card in cards)
    known_categories = (
        {category for category, items in node.value.items() if isinstance(items, list)}
        if isinstance(node.value, dict)
        else set()
    )
    valid_counts = Counter(card.category for card in cards if card.quantity is not None)
    categories = [
        CategoryCounts(
            category=category,
            entry_count=entry_counts[category],
            valid_quantity_count=valid_counts[category],
        )
        for category in sorted(known_categories | entry_counts.keys())
    ]
    batch.decks.append(
        Deck(
            **row.common(),
            tournament_id=tournament.id,
            observation_group_id=tournament.observation_group_id,
            standing_id=standing.id,
            **(
                {"format_id": tournament.format_id}
                if "format_id" in tournament.model_fields_set
                else {}
            ),
            structural_status=structure.structure,
            total_valid_quantity=total,
            quantity_completeness=quantity_completeness,
            categories=categories,
            expected_size=structure.expected_size,
            size_status=size_status,
            legality_status="unknown",
        )
    )


def _project_printings(
    cards: list[DeckCard],
    processing: Processing,
    issues: list[ValidationIssue],
) -> list[SourceCardPrinting]:
    groups = defaultdict(list)
    for card in cards:
        if card.source_printing_id is not None:
            groups[card.source_printing_id].append(card)
    result = []
    for identifier, matching in sorted(groups.items()):
        first = min(matching, key=lambda card: card.id)
        names = sorted({card.name for card in matching if card.name is not None})
        row = _Row("source_card_printings", identifier, first.lineage, processing, issues)
        if len(names) > 1:
            row.note(
                "conflicting_printing_names",
                "/name",
                "Multiple labels share one source-scoped printing identity.",
                domain=True,
            )
        result.append(
            SourceCardPrinting(
                **row.common(),
                set_code=first.set_code,
                collector_number=first.collector_number,
                observed_names=names[:5],
                distinct_name_count=len(names),
                observation_count=len(matching),
                name_status="missing"
                if not names
                else "consistent"
                if len(names) == 1
                else "conflicting",
            )
        )
    return result


def normalize_acquisition(
    acquisition: Acquisition,
    processed_at: datetime,
    *,
    top64: bool = False,
    minimized_coverage: dict[str, dict[str, Any]] | None = None,
) -> NormalizedBatch:
    """Normalize a verified acquisition, optionally selecting the portfolio cohort in memory."""
    if minimized_coverage is not None and not top64:
        raise ValueError("Minimized coverage requires portfolio normalization.")
    _verify_identity(acquisition)
    source = extract_records(acquisition)
    if top64 and len(source["details"]) > EVENT_LIMIT:
        raise ValueError("Portfolio normalization exceeds the tournament cap.")
    processing = Processing(
        schema_version=SCHEMA_VERSION,
        normalization_version=NORMALIZATION_VERSION,
        processed_at=processed_at,
    )
    batch = NormalizedBatch(extracted_counts={name: len(rows) for name, rows in source.items()})
    if top64:
        batch.extracted_counts.update(standings=0, decklists=0, cards=0)
    listings = {row.value["id"]: row for row in source["listings"]}
    standings = defaultdict(list)
    for row in source["standings"]:
        standings[row.lineage.tournament_id].append(row)
    standing_files = {
        item.lineage.tournament_id: item.lineage
        for item in acquisition.snapshots
        if item.entity == "standings"
    }
    decks = {row.parent_id: row for row in source["decklists"]}
    cards = defaultdict(list)
    for row in source["cards"]:
        cards[row.parent_id].append(row)
    for detail in source["details"]:
        identifier = detail.value["id"]
        lineage = _evidence(detail.lineage)
        listing = listings[identifier]
        listing_evidence = _evidence(listing.lineage)
        standing_file = _evidence(standing_files[identifier])
        tournament_id = identity("tournament", lineage.provider, lineage.game, identifier)
        group = TournamentObservation(
            id=identity(
                "tournament-observation",
                tournament_id,
                lineage.snapshot_observation_id,
                standing_file.snapshot_observation_id,
                listing_evidence.snapshot_observation_id,
                *((COHORT_POLICY,) if top64 else ()),
                *(("portfolio-minimized/1",) if minimized_coverage is not None else ()),
            ),
            tournament_id=tournament_id,
            detail=lineage,
            standings=standing_file,
            listing=listing_evidence,
        )
        batch.groups.append(group)
        local_standings = standings[identifier]
        full_count = len(local_standings)
        if top64:
            if (
                acquisition.game != "PTCG"
                or detail.value.get("format") != "STANDARD"
                or detail.value.get("isOnline") is not True
            ):
                raise ValueError("Portfolio normalization requires online Pokémon TCG Standard.")
            if minimized_coverage is None:
                selection = select_top64([record.value for record in local_standings])
                local_standings = [local_standings[index] for index in selection.positions]
                selected_counts = {
                    **selection.counts(),
                    "placement_collisions": selection.collisions,
                    "available_top64_decklists": sum(
                        record.value.get("decklist") is not None for record in local_standings
                    ),
                }
            else:
                selected_counts = minimized_coverage[identifier]
                full_count = selected_counts["observed_standings"]
                if len(local_standings) != selected_counts["qualifying_top64"]:
                    raise ValueError("Retained standings disagree with minimized coverage.")
            batch.extracted_counts["standings"] += len(local_standings)
            coverage = batch.portfolio_coverage[group.id] = {
                **selected_counts,
                "standings_sha256": standing_file.sha256,
            }
            before_decks = len(batch.decks)
        trow = _Row("tournaments", tournament_id, lineage, processing, batch.issues)
        if top64:
            context_fields = {"id", "game", "format", "date", "players", "isOnline"}
            detail = replace(
                detail,
                value={key: detail.value[key] for key in context_fields & detail.value.keys()},
            )
            listing = replace(
                listing,
                value={key: listing.value[key] for key in context_fields & listing.value.keys()},
            )
        tournament = _tournament(
            detail, listing, group, len(local_standings), trow, full_standing_count=full_count
        )
        batch.tournaments.append(tournament)
        for record in local_standings:
            sid = record.lineage.snapshot_record_id
            node = decks.get(sid)
            state = (
                ("missing" if "decklist" not in record.value else "null")
                if node is None
                else (check_deck(tournament.game, tournament.format_id, node.value).structure)
            )
            row = _Row(
                "standings",
                identity("standing", sid, COHORT_POLICY) if top64 else identity("standing", sid),
                _evidence(record.lineage),
                processing,
                batch.issues,
            )
            standing = _standing(
                replace(record, value={}) if top64 else record,
                tournament,
                "present" if state == "valid" else state,
                row,
            )
            batch.standings.append(standing)
            if node is not None:
                deck_cards = cards[node.lineage.snapshot_record_id]
                if top64:
                    batch.extracted_counts["decklists"] += 1
                    batch.extracted_counts["cards"] += len(deck_cards)
                _normalize_deck(
                    node,
                    deck_cards,
                    tournament,
                    standing,
                    processing,
                    batch,
                )
        if top64:
            local_decks = batch.decks[before_decks:]
            coverage.update(
                reported_participants=tournament.reported_participant_count,
                eligible_top64_decks=sum(
                    deck.storage_eligible
                    and deck.structural_status == "valid"
                    and deck.quantity_completeness == "complete"
                    and deck.size_status == "expected"
                    for deck in local_decks
                ),
            )
            if minimized_coverage is None:
                coverage.update(
                    missing_top64_decklists=len(local_standings)
                    - coverage["available_top64_decklists"],
                    structurally_valid_top64_decklists=sum(
                        deck.structural_status == "valid" for deck in local_decks
                    ),
                )
            elif coverage["eligible_top64_decks"] != selected_counts["eligible_top64_decks"]:
                raise ValueError("Normalized deck eligibility disagrees with minimized coverage.")
            coverage["ineligible_top64_decklists"] = (
                coverage["available_top64_decklists"] - coverage["eligible_top64_decks"]
            )
    batch.source_card_printings = _project_printings(batch.deck_cards, processing, batch.issues)
    return batch
