"""Reviewed technical crosswalk from canonical input bundles."""

from functools import cache

from tcg_intelligence.models.entities import (
    Deck,
    DeckCard,
    SourceCardPrinting,
    Standing,
    Tournament,
)
from tcg_intelligence.storage.collections import collection_schemas

from .models import Dependency, FieldMapping

MODELS = {
    "tournaments": Tournament,
    "standings": Standing,
    "decks": Deck,
    "deck_cards": DeckCard,
    "source_card_printings": SourceCardPrinting,
}
# Tournament paths refer to the embedded snapshot for database analytics.
FIELDS = {
    "T": (
        "tournaments._id",
        "tournaments.game",
        "tournaments.provider",
        "tournaments.scheduled_start_at",
        "tournaments.observation_group_id",
    ),
    "N": ("tournaments.reported_participant_count",),
    "F": ("tournaments.format_id",),
    "M": ("tournaments.event_mode",),
    "O": ("tournaments.organizer.source_organizer_id",),
    "I": (),
    "H": (),
    "G": (),
    "S": (
        "standings._id",
        "standings.observation_group_id",
        "standings.archetype.source_archetype_id",
    ),
    "J": ("standings.placement", "tournaments.completion_status"),
    "R": ("standings.record.wins", "standings.record.losses", "standings.record.ties"),
    "X": (),
    "L": (),
    "D": (
        "standings._id",
        "standings.observation_group_id",
        "standings.decklist_state",
        "decks._id",
        "decks.standing_id",
        "decks.observation_group_id",
        "decks.structural_status",
        "decks.quantity_completeness",
        "decks.total_valid_quantity",
        "decks.size_status",
        "deck_cards.deck_id",
        "deck_cards.observation_group_id",
        "deck_cards.category",
        "deck_cards.quantity",
    ),
    "K": (
        "deck_cards.set_code",
        "deck_cards.collector_number",
        "deck_cards.source_printing_id",
        "source_card_printings.set_code",
        "source_card_printings.collector_number",
    ),
    "C": (),
    "V": (),
    "Y": (),
}
OPTIONAL = {
    "T": (
        "tournaments.name",
        "tournaments.format_id",
        "tournaments.event_mode",
        "tournaments.observed_standing_count",
        "tournaments.lineage.snapshot_path",
    ),
    "M": ("tournaments.platform",),
    "O": ("tournaments.organizer.name",),
    "S": ("standings.archetype.name",),
    "D": ("decks.expected_size", "decks.legality_status", "deck_cards.name"),
}
PARTIAL = {
    "standings.decklist_state",
    "standings.placement",
    "standings.archetype.source_archetype_id",
    "standings.archetype.name",
    "tournaments.platform",
}
STATES = {
    "tournaments.completion_status": "unobserved",
    "decks.legality_status": "unobserved",
    "standings.record.wins": "semantically_unverified",
    "standings.record.losses": "semantically_unverified",
    "standings.record.ties": "semantically_unverified",
    "tournaments.organizer.name": "unmeasured",
}
DEPENDENCIES = {
    "history": ("coverage", "Verify comparable acquisition windows, lookback and follow-up."),
    "player_identity": (
        "proposed",
        "Validate stable provider-scoped player identities and matching.",
    ),
    "player_permission": (
        "access",
        "Obtain explicit permission and retention controls for player data.",
    ),
    "geography": ("external", "Acquire verified event geography and regional keys."),
    "completion": ("semantic", "Obtain affirmative event completion and verified final standings."),
    "match_semantics": (
        "semantic",
        "Verify wins, losses, draws, byes and double losses at match grain.",
    ),
    "pairings": (
        "proposed",
        "Validate authorized match or pairing records and both sides of each match.",
    ),
    "release_legality_dates": (
        "external",
        "Acquire release, platform and legality dates at the applicable grain.",
    ),
    "card_catalog": (
        "external",
        "Acquire an authoritative catalog and validate the eligible card pool.",
    ),
    "gameplay_mapping": (
        "external",
        "Validate gameplay equivalence across printings with versioned evidence.",
    ),
    "printing_mapping": ("external", "Validate source-to-canonical printing or variant matches."),
    "product_mapping": ("external", "Map verified printing variants to marketplace product IDs."),
    "prices": (
        "external",
        "Acquire comparable price observations, including histories where required.",
    ),
    "commercial_data": (
        "access",
        "Obtain authorized sales, inventory, offer or transaction histories.",
    ),
    "definition_review": (
        "semantic",
        "Resolve the listed definition or eligibility issue with the KPI owner.",
    ),
    "archetype_comparability": (
        "semantic",
        "Review classification versions before pooling unlike scopes.",
    ),
    "deck_scope": (
        "coverage",
        "Measure cohort-specific eligibility and disclose channel coverage.",
    ),
    "real_db_retention": (
        "access",
        "Verify documented permission for persistent real H1 database loading.",
    ),
}
BUNDLE_DEPS = {
    "I": ("player_identity", "player_permission"),
    "H": ("history",),
    "G": ("geography",),
    "J": ("completion",),
    "R": ("match_semantics",),
    "X": ("pairings",),
    "L": ("release_legality_dates",),
    "C": ("card_catalog",),
    "V": ("printing_mapping", "product_mapping", "prices"),
    "Y": ("commercial_data",),
}
# Related formula requirements are inherited. These are additional explicit review decisions.
EXTRA_DEPS = {
    "C2-008": ("gameplay_mapping",),
    "C4-002": ("gameplay_mapping",),
    "C4-012": ("gameplay_mapping",),
    "C6-006": ("gameplay_mapping",),
    "C6-008": ("gameplay_mapping", "printing_mapping"),
}
# Review issues are confined to unresolved calculation policy, kept out of canonical text.
REVIEW = {
    "B1-006": "The large-event threshold is a configurable policy and has no approved value.",
    "B5-002": "Approve the rank-assessable event and ambiguous-outcome policy before execution.",
    "C2-005": "Specify a common catalog identity grain and time-specific eligible pool.",
    "C3-001": "Provider precedence and the eligible price observation policy require approval.",
    "C3-014": "The input matrix includes price observations, while the formula sums completed units. Review which market fields are required for transaction eligibility.",
    "C3-015": "The input matrix includes price observations, while the formula uses offer lifecycle timestamps. Review which price fields are required for comparable offers.",
    "C5-006": "Select the weighted or unweighted identity comparison and declare the identity grain.",
    "C8-001": "The J bundle is conditional for ranked breakdowns. All-standing coverage has no finality requirement.",
}


def dependency(key: str) -> Dependency:
    """Return a typed description of one reviewed capability gap."""
    kind, action = DEPENDENCIES[key]
    return Dependency(id=key, kind=kind, action=action)


def _node(schema: dict, part: str, root: dict) -> tuple[dict, bool]:
    nullable = False
    if "anyOf" in schema:
        alternatives = schema["anyOf"]
        non_null = [item for item in alternatives if item.get("type") != "null"]
        nullable = len(non_null) < len(alternatives)
        if len(non_null) != 1:
            raise ValueError("Unsupported union in metric field mapping.")
        schema = non_null[0]
    if "$ref" in schema:
        schema = root["$defs"][schema["$ref"].rsplit("/", 1)[-1]]
    if part and part not in schema.get("properties", {}):
        raise ValueError(f"Unknown metric field segment: {part}")
    return schema, nullable


def _bson_parts(schema: dict, fields: list[str]) -> list[str]:
    for field in fields:
        if "anyOf" in schema:
            schema = next(item for item in schema["anyOf"] if "properties" in item)
        schema = schema["properties"][field]
    kinds = schema.get("bsonType") or [
        item["bsonType"] for item in schema.get("anyOf", []) if "bsonType" in item
    ]
    flattened = [kinds] if isinstance(kinds, str) else kinds
    return sorted(
        {kind for value in flattened for kind in ([value] if isinstance(value, str) else value)}
    )


@cache
def _schemas(collection: str) -> tuple[dict, dict]:
    if collection not in MODELS:
        raise ValueError(f"Unknown metric entity: {collection}")
    storage = collection_schemas()
    bson = (
        storage["tournament_observations"]["properties"]["tournament"]
        if collection == "tournaments"
        else storage[collection]
    )
    return MODELS[collection].model_json_schema(), bson


@cache
def field_mapping(path: str, *, required: bool) -> FieldMapping:
    """Check a scalar field against both the normalized and stored contracts."""
    collection, *parts = path.split(".")
    if not parts:
        raise ValueError("A metric field mapping needs an entity and field.")
    root, bson = _schemas(collection)
    node = root
    nullable = omittable = False
    for part in parts:
        node, parent_nullable = _node(node, part, root)
        nullable |= parent_nullable
        omittable |= part not in node.get("required", [])
        node = node["properties"][part]
    leaf, leaf_nullable = _node(node, "", root)
    types = _bson_parts(bson, parts)
    json_type = leaf.get("type")
    expected: dict[str, set[str]] = {
        "string": {"date" if leaf.get("format") == "date-time" else "string"},
        "integer": {"int", "long"},
        "boolean": {"bool"},
    }
    if json_type not in expected or set(types) - {"null"} != expected[json_type]:
        raise ValueError(f"Unsupported or incompatible scalar metric field: {path}")
    if ("null" in types) != leaf_nullable:
        raise ValueError(f"Incompatible BSON nullability: {path}")
    return FieldMapping(
        path=path,
        json_type=leaf.get("format", json_type),
        bson_types=types,
        nullable=nullable or leaf_nullable,
        omittable=omittable,
        required=required,
        h1_state=STATES.get(path, "partial" if path in PARTIAL else "observed"),
    )


def mapped_fields(bundles: set[str], metric_id: str) -> list[FieldMapping]:
    """Resolve bundle union and conditional availability-only requirements."""
    required = {path for bundle in bundles for path in FIELDS[bundle]}
    optional = {path for bundle in bundles for path in OPTIONAL.get(bundle, ())}
    if metric_id == "C8-001":
        required = {path for path in required if path.startswith(("tournaments.", "standings."))}
        optional.update({"standings.placement", "tournaments.completion_status"})
        required -= optional
    if metric_id in {"C2-001", "C2-002"}:
        identity = {
            "deck_cards.collector_number",
            "deck_cards.source_printing_id",
            "source_card_printings.set_code",
            "source_card_printings.collector_number",
        }
        optional.update(identity)
        required -= identity
    return [field_mapping(path, required=path in required) for path in sorted(required | optional)]
