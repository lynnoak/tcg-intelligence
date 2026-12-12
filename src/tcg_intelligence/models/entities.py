"""Canonical models for competition and source-card observations."""

from typing import Annotated, Literal

from pydantic import Field

from .common import Contract, Count, Entity, PositiveCount, Text, UtcDatetime

type DeckState = Literal["missing", "null", "empty", "invalid", "present"]


class Organizer(Contract):
    source_organizer_id: Text | None = None
    name: Text | None = None


class Phase(Contract):
    number: Count | None = None
    kind: Text | None = None
    rounds: Count | None = None
    mode: Text | None = None


class Tournament(Entity):
    source_tournament_id: Text
    observation_group_id: Text
    name: Text | None = None
    format_id: Text | None = None
    scheduled_start_at: UtcDatetime | None = None
    reported_participant_count: Count | None = None
    observed_standing_count: Count
    event_mode: Literal["online", "in_person", "unknown"]
    organizer: Organizer | None = None
    platform: Text | None = None
    is_public: bool | None = None
    submission_flag: bool | None = None
    phases: list[Phase] | None = None
    completion_status: Literal["unknown", "completed", "ongoing", "cancelled"]


class Score(Contract):
    wins: Count | None = None
    losses: Count | None = None
    ties: Count | None = None


class Archetype(Contract):
    source_archetype_id: Text | None = None
    name: Text | None = None


class Standing(Entity):
    tournament_id: Text
    observation_group_id: Text
    placement: PositiveCount | None = None
    record: Score | None = None
    archetype: Archetype | None = None
    drop_marker: Count | None = None
    decklist_state: DeckState


class CategoryCounts(Contract):
    category: str
    entry_count: Count
    valid_quantity_count: Count


class Deck(Entity):
    tournament_id: Text
    observation_group_id: Text
    standing_id: Text
    format_id: Text | None = None
    structural_status: Literal["empty", "invalid", "valid"]
    total_valid_quantity: Count | None
    quantity_completeness: Literal["complete", "incomplete", "not_assessable"]
    categories: list[CategoryCounts]
    expected_size: PositiveCount | None
    size_status: Literal["expected", "unexpected", "not_applicable", "not_assessable"]
    legality_status: Literal["unknown"]


class DeckCard(Entity):
    tournament_id: Text
    observation_group_id: Text
    deck_id: Text
    category: str
    ordinal: Count
    name: Text | None = None
    set_code: Text | None = None
    collector_number: Text | None = None
    quantity: PositiveCount | None = None
    source_printing_id: Text | None = None


class SourceCardPrinting(Entity):
    set_code: Text
    collector_number: Text
    observed_names: Annotated[list[Text], Field(max_length=5)]
    distinct_name_count: Count
    observation_count: PositiveCount
    name_status: Literal["missing", "consistent", "conflicting"]
