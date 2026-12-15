"""Internal scope decision, independent of provider rights."""

RESEARCH = "real_local_research"


def limitless_retention_block(policy: str = "synthetic", *, portfolio: bool = False) -> str | None:
    """Only minimized Portfolio v1 can use the private research exception."""
    if policy == RESEARCH and portfolio:
        return None
    if policy in ("real_public", "real_commercial"):
        return "Public and commercial processing are disabled."
    return "Real writes require explicit local research policy and minimized Portfolio v1 evidence."
