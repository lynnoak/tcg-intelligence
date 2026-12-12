"""Current real Limitless database-retention decision."""

LIMITLESS_RETENTION_BLOCK = (
    "Local database retention of Limitless records has not been verified. "
    "Use the isolated synthetic integration workflow for live writes."
)


def limitless_retention_block() -> str:
    """Return the existing fail-closed decision for real Limitless MongoDB writes."""
    return LIMITLESS_RETENTION_BLOCK
