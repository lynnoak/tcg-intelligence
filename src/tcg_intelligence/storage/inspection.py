"""Read-only, observed-data smoke queries using coherent published groups."""

from collections import Counter

from .artifact_reader import Document
from .collections import INDEXES
from .ingestion import select_observations
from .mongodb import MongoDatabase


def _plan(database: MongoDatabase, collection: str, query: Document) -> Document:
    result = database.command(
        {"explain": {"find": collection, "filter": query}, "verbosity": "executionStats"}
    )
    winning = result["queryPlanner"]["winningPlan"]
    stages = []
    indexes = []
    stack = [winning]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            if "stage" in item:
                stages.append(item["stage"])
            if "indexName" in item:
                indexes.append(item["indexName"])
            stack.extend(value for value in item.values() if isinstance(value, (dict, list)))
        elif isinstance(item, list):
            stack.extend(item)
    stats = result["executionStats"]
    return {
        "collection": collection,
        "stages": sorted(set(stages)),
        "indexes": sorted(set(indexes)),
        "returned": stats["nReturned"],
        "documents_examined": stats["totalDocsExamined"],
        "keys_examined": stats["totalKeysExamined"],
    }


def inspect_observations(database: MongoDatabase, *, acquisition_id: str | None = None) -> Document:
    """Describe published observed cohorts without ranking or business KPI claims."""
    groups = select_observations(database, acquisition_id=acquisition_id)
    selected = [group["_id"] for group in groups]
    query = {"observation_group_id": {"$in": selected}}
    mode = {group["_id"]: group["tournament"]["event_mode"] for group in groups}
    standing_by_event: Counter[str] = Counter()
    standing_by_mode: Counter[str] = Counter()
    available_by_mode: Counter[str] = Counter()
    archetypes: Counter[str] = Counter()
    for standing in database.standings.find(
        query, {"observation_group_id": 1, "decklist_state": 1, "archetype": 1}
    ):
        group_id = standing["observation_group_id"]
        standing_by_event[group_id] += 1
        standing_by_mode[mode[group_id]] += 1
        available_by_mode[mode[group_id]] += standing["decklist_state"] == "present"
        archetype = (standing.get("archetype") or {}).get("source_archetype_id")
        if archetype:
            archetypes[archetype] += 1
    sizes: Counter[str] = Counter()
    for deck in database.decks.find(query, {"total_valid_quantity": 1}):
        sizes[str(deck.get("total_valid_quantity"))] += 1
    sets: Counter[str] = Counter()
    printings = set()
    card_count = 0
    for card in database.deck_cards.find(
        query, {"set_code": 1, "quantity": 1, "source_printing_id": 1}
    ):
        card_count += 1
        if card.get("source_printing_id"):
            printings.add(card["source_printing_id"])
        if card.get("set_code") is not None and card.get("quantity") is not None:
            sets[card["set_code"]] += card["quantity"]
    return {
        "cohort": "published observed data; finality not inferred",
        "physical_counts": {
            name: database[name].count_documents({})
            for name in (
                *INDEXES,
                "project_metadata",
                "_connection_test",
            )
        },
        "selected_observation_count": len(groups),
        "observed_tournaments_by_mode": dict(Counter(mode.values())),
        "observed_standing_counts_per_tournament": sorted(
            standing_by_event[group] for group in selected
        ),
        "decklist_availability_by_mode": {
            key: {"available": available_by_mode[key], "standing_denominator": total}
            for key, total in sorted(standing_by_mode.items())
        },
        "deck_quantity_distribution": dict(sorted(sizes.items())),
        "observed_card_entry_count": card_count,
        "observed_printing_count": len(printings),
        "observed_quantities_by_source_set": dict(sorted(sets.items())),
        "observed_archetype_counts": dict(sorted(archetypes.items())),
        "archetype_denominator": sum(standing_by_mode.values()),
        "execution_plans": [
            _plan(
                database,
                "standings",
                {"observation_group_id": selected[0], "placement": {"$lte": 16}},
            ),
            _plan(database, "deck_cards", {"observation_group_id": selected[0]}),
        ]
        if selected
        else [],
    }
