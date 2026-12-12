"""Fixed synthetic calculations used to validate metric contracts."""

from .models import Result

# Hand-checked oracle for the latest synthetic cohort.
EXPECTED = {
    "B1-001": (2, None),
    "B1-002": (4, None),
    "C8-001": (2, 4),
    "C1-001": (1, 2),
    "C1-002": (6, None),
    "C2-001": (10, 120),
    "C2-002": (1, 2),
}
UNITS = {
    "B1-001": "events",
    "B1-002": "participant-events",
    "C8-001": "proportion",
    "C1-001": "proportion",
    "C1-002": "copies",
    "C2-001": "proportion",
    "C2-002": "proportion",
}
# Each tuple is (deck, set, collector number, quantity). The first two entries
# share an identity. The third uses the same label in the synthetic archive.
ROWS = [
    ("deck-a", "TEST", "001", 4),
    ("deck-a", "TEST", "001", 2),
    ("deck-a", "TEST", "002", 4),
    ("deck-a", "OTHER", "010", 50),
    ("deck-b", "OTHER", "010", 60),
]


def python_reference() -> dict[str, tuple[int, int | None]]:
    """Compute an independent reference from the hand-authored synthetic rows."""
    events = [(2, [True, True]), (2, [False, False])]
    all_decks = {deck for deck, _, _, _ in ROWS}
    containing = [row for row in ROWS if row[1:3] == ("TEST", "001")]
    set_rows = [row for row in ROWS if row[1] == "TEST"]
    return {
        "B1-001": (len(events), None),
        "B1-002": (sum(reported for reported, _ in events), None),
        "C8-001": (
            sum(sum(states) for _, states in events),
            sum(len(states) for _, states in events),
        ),
        "C1-001": (len({row[0] for row in containing}), len(all_decks)),
        "C1-002": (sum(row[3] for row in containing), None),
        "C2-001": (sum(row[3] for row in set_rows), sum(row[3] for row in ROWS)),
        "C2-002": (len({row[0] for row in set_rows}), len(all_decks)),
    }


def example_result(
    metric_id: str,
    parts: tuple[int, int | None],
    *,
    coverage: dict[str, int],
    evidence: str,
    warnings: list[str],
    missing: bool = False,
) -> Result:
    """Format a fixed prototype with distinct undefined and valid-zero states."""
    numerator, denominator = parts
    status = "available"
    if missing:
        status = "missing_data"
    elif coverage["selected_groups"] == 0:
        status = "empty_cohort"
    elif denominator == 0:
        status = "zero_denominator"
    value = None
    if status == "available":
        value = numerator if denominator is None else numerator / denominator
    filters = {"game": "PTCG"}
    if metric_id.startswith("C1-"):
        filters.update(set_code="TEST", collector_number="001")
    if metric_id.startswith("C2-"):
        filters.update(set_code="TEST")
    return Result(
        metric_id=metric_id,
        cohort="latest published synthetic observations",
        dimensions={},
        filters=filters,
        numerator=None if missing else numerator,
        denominator=denominator,
        value=value,
        unit=UNITS[metric_id],
        status=status,
        coverage=coverage,
        evidence=[evidence],
        warnings=warnings,
    )
